"""Cross-platform shell command risk classification (Windows PowerShell/cmd + POSIX).

Replaces the Windows-only regex denylist in actions/terminal.py. Still a
guardrail, not a sandbox: it fails *closed* on constructs it cannot parse
(command substitution, pipes into interpreters, encoded commands) and the OS
permission model (UAC / sudo) remains the real boundary.

classify(command) -> Risk(level, reasons)
    level "safe"    : run directly
    level "confirm" : needs the on-screen confirmation gate
"""
from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field

# Programs that are destructive or change power/disk state no matter the args.
_ALWAYS_CONFIRM = {
    "shutdown", "poweroff", "halt", "reboot", "telinit", "init",
    "mkfs", "fdisk", "parted", "wipefs", "shred", "diskpart", "format",
    "stop-computer", "restart-computer", "format-volume", "clear-disk",
    "initialize-disk", "remove-partition", "systemreset", "bcdedit", "cipher",
    "userdel", "deluser", "passwd", "chpasswd", "crontab", "visudo",
    "iptables", "nft", "ufw", "netsh", "sc", "schtasks",
}
_RM_LIKE = {"rm", "rmdir", "rd", "del", "erase", "remove-item", "ri", "unlink", "trash"}
_RECURSIVE_FLAG = re.compile(r"^(-[a-z]*r[a-z]*|--recursive|-recurse|/s)$", re.I)
_FORCE_FLAG = re.compile(r"^(-[a-z]*f[a-z]*|--force|-force|/q|/f)$", re.I)
_WRAPPERS = {"sudo", "doas", "env", "nohup", "nice", "ionice", "time", "command",
             "builtin", "exec", "xargs", "timeout", "stdbuf", "setsid", "start", "call"}
_SHELLS = {"sh", "bash", "zsh", "dash", "fish", "ksh", "csh", "powershell", "pwsh",
           "cmd", "python", "python3", "py", "perl", "ruby", "node", "iex",
           "invoke-expression"}
_SYSTEMCTL_BAD = {"poweroff", "reboot", "halt", "kexec", "suspend", "hibernate", "isolate", "mask"}
_SEPARATORS = re.compile(r"\|\||&&|;|\||&|\r?\n")
_SUBST = re.compile(r"\$\(|`")
_PIPE_TO_SHELL = re.compile(r"\|\s*(?:sudo\s+)?(?:\S*/)?(?:sh|bash|zsh|dash|python3?|perl|ruby|iex|invoke-expression|powershell|pwsh)\b", re.I)
_REDIRECT_DEV = re.compile(r">\s*/dev/(?:sd|nvme|hd|vd|mmcblk)", re.I)
_FORK_BOMB = re.compile(r":\s*\(\s*\)\s*\{")
_ENCODED = re.compile(r"-e(?:nc(?:odedcommand)?)?\s+[A-Za-z0-9+/=]{20,}", re.I)
_DESTRUCTIVE_PATH = re.compile(r"^(?:/|~|\$home|%userprofile%|%systemroot%|[a-z]:\\?|\*)$", re.I)


@dataclass
class Risk:
    level: str = "safe"
    reasons: list[str] = field(default_factory=list)

    @property
    def needs_confirmation(self) -> bool:
        return self.level == "confirm"


def _basename(tok: str) -> str:
    t = tok.strip("\"'")
    t = re.split(r"[\\/]", t)[-1]
    t = t.lower()
    for ext in (".exe", ".cmd", ".bat", ".com", ".ps1"):
        if t.endswith(ext):
            t = t[: -len(ext)]
    return t


def _split_tokens(segment: str) -> list[str]:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def _check_segment(segment: str, reasons: list[str]) -> None:
    toks = _split_tokens(segment.strip())
    # Peel wrappers (sudo, env VAR=x, \rm style escapes, absolute paths).
    while toks:
        head = _basename(toks[0].lstrip("\\"))
        if head in _WRAPPERS or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]):
            if head == "sudo" or head == "doas":
                reasons.append("privilege escalation (sudo/doas)")
            toks = toks[1:]
            while toks and toks[0].startswith("-") and head in {"sudo", "doas", "env", "nice", "timeout", "nohup"}:
                toks = toks[1:]
            continue
        break
    if not toks:
        return
    prog = _basename(toks[0].lstrip("\\"))
    args = toks[1:]
    low = [a.lower() for a in args]

    if prog in _ALWAYS_CONFIRM:
        if prog in {"init"} and not any(a in {"0", "6"} for a in args):
            pass
        elif prog in {"sc", "schtasks", "netsh", "crontab"} and (not args or low[0] in {"query", "show", "-l", "/query"}):
            pass
        elif prog == "format" and not args:
            pass
        else:
            reasons.append(f"high-impact command '{prog}'")
            return
    if prog.startswith("mkfs") or prog.startswith("mke2fs"):
        reasons.append("filesystem creation")
        return
    if prog == "dd" and any(a.startswith("of=") for a in low):
        reasons.append("dd write (can overwrite devices/files)")
        return
    if prog == "systemctl" and any(a in _SYSTEMCTL_BAD for a in low):
        reasons.append("systemctl power/state change")
        return
    if prog in _RM_LIKE:
        recursive = any(_RECURSIVE_FLAG.match(a) for a in args)
        force = any(_FORCE_FLAG.match(a) for a in args)
        wild = any(("*" in a or "?" in a) for a in args)
        broad = any(_DESTRUCTIVE_PATH.match(a.strip("\"'")) for a in args if not a.startswith("-"))
        if recursive or wild or broad or (force and prog in {"rm", "del", "erase"}):
            reasons.append(f"destructive delete ('{prog}' recursive/forced/wildcard)")
            return
    if prog in {"eval", "source", "."} and any(_basename(a) in {"curl", "wget"} or "<(" in a for a in args):
        reasons.append("eval/source of downloaded text")
        return
    if prog in {"truncate"}:
        reasons.append("truncate (destroys file contents)")
        return
    if prog in {"mv", "cp", "move", "move-item", "copy-item"}:
        plain = [a for a in args if not a.startswith("-")]
        if any(a == "/dev/null" for a in plain) or (plain and _DESTRUCTIVE_PATH.match(plain[0])):
            reasons.append(f"{prog} of a broad/root path or to /dev/null")
            return
    if prog in {"remove-item", "ri"} and not [a for a in args if not a.startswith("-")]:
        reasons.append("Remove-Item with piped (unbounded) input")
        return
    if prog in _SHELLS and any(a in {"-c", "-e", "-command"} for a in low):
        payload = " ".join(args)
        if re.search(r"rmtree|os\.(?:remove|unlink|rmdir)|unlink|shutil\.|rm\s+-[a-z]*r|Remove-Item|system\(|Popen\(", payload):
            reasons.append("inline interpreter code that deletes or spawns commands")
            return
    if prog == "find" and any(a in {"-delete"} for a in low):
        reasons.append("find -delete")
        return
    if prog == "find" and "-exec" in low and any(_basename(a) in _RM_LIKE for a in args):
        reasons.append("find -exec rm")
        return
    if prog == "git":
        if "clean" in low and any(re.match(r"^-[a-z]*f", a) for a in low):
            reasons.append("git clean -f (deletes untracked files)")
            return
        if "reset" in low and "--hard" in low:
            reasons.append("git reset --hard (discards work)")
            return
        if "push" in low and any(a in {"--force", "-f", "--force-with-lease"} for a in low):
            reasons.append("git force push")
            return
    if prog in {"chmod", "chown", "chgrp"} and any(_RECURSIVE_FLAG.match(a) for a in args):
        reasons.append(f"recursive {prog}")
        return
    if prog == "reg" and low[:1] in (["delete"], ["add"], ["import"]):
        reasons.append("registry modification")
        return
    if prog in {"set-executionpolicy", "disable-windowsoptionalfeature", "set-mppreference"}:
        reasons.append("security-relevant system setting")
        return
    if prog in {"iex", "invoke-expression"}:
        reasons.append("Invoke-Expression of dynamic text")
        return
    if prog in {"curl", "wget", "invoke-webrequest", "iwr", "invoke-restmethod", "irm"} and \
            any(a in {"-o", "-O", "--output", "-outfile"} for a in low) and any(a.startswith("/etc") or a.startswith("/usr") or a.startswith("/bin") or a.lower().startswith("c:\\windows") for a in args):
        reasons.append("download written into a system location")
        return


def classify(command: str) -> Risk:
    text = (command or "").strip()
    reasons: list[str] = []
    if not text:
        return Risk()
    if _FORK_BOMB.search(text):
        reasons.append("fork bomb pattern")
    if _PIPE_TO_SHELL.search(text):
        reasons.append("pipes downloaded/dynamic text into an interpreter")
    if _REDIRECT_DEV.search(text):
        reasons.append("redirect to raw block device")
    if re.search(r"\b(?:eval|source)\b.*\b(?:curl|wget|iwr|invoke-webrequest)\b", text, re.I):
        reasons.append("eval/source of downloaded text")
    if re.search(r"\b(?:python3?|py|perl|ruby|node)\b\s+-[ce]\b.*(?:rmtree|os\.(?:remove|unlink|rmdir|system)|unlink|\brm\s+-[a-z]*r|subprocess|child_process)", text, re.I):
        reasons.append("inline interpreter code that deletes or spawns commands")
    if re.search(r"<\(\s*(?:curl|wget)\b", text):
        reasons.append("process substitution of downloaded text")
    if _ENCODED.search(text):
        reasons.append("encoded/obfuscated command")
    if _SUBST.search(text):
        # Substitution hides the real command from us: fail closed only when
        # a risky program also appears; plain `echo $(date)` stays safe.
        inner = re.findall(r"\$\(([^)]*)\)|`([^`]*)`", text)
        for a, b in inner:
            _check_segment(a or b, reasons)
    for seg in _SEPARATORS.split(text):
        if seg.strip():
            _check_segment(seg, reasons)
            # Interpreter -c / -Command wrappers: inspect the payload too.
            toks = _split_tokens(seg)
            if toks and _basename(toks[0]) in _SHELLS:
                for i, t in enumerate(toks[1:], 1):
                    if t.lower() in {"-c", "-command", "/c", "-lc"} and i + 1 < len(toks):
                        sub = classify(" ".join(toks[i + 1:]))
                        reasons.extend(sub.reasons)
    return Risk("confirm" if reasons else "safe", sorted(set(reasons)))


def requires_confirmation(command: str) -> bool:
    return classify(command).needs_confirmation

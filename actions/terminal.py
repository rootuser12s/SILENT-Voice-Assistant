"""Voice-driven terminal execution for SILENT V2.

Commands run immediately, except machine power/reset and clearly destructive
system commands, which require the on-screen confirmation gate.
"""
from __future__ import annotations

import os
import platform
import re
import subprocess
import time
from pathlib import Path

from core import confirm as confirm_gate

BASE_DIR = Path(__file__).resolve().parents[1]
MAX_COMMAND_CHARS = 2000
MAX_OUTPUT_CHARS = 12000

_SAFE_READ_ONLY = (
    re.compile(r"^pwd$", re.I),
    re.compile(r"^dir(?:\s+[a-z]:\\[^;&|<>]*)?$", re.I),
    re.compile(r"^get-childitem(?:\s+-path\s+[^;&|<>]+)?$", re.I),
    re.compile(r"^get-location$", re.I),
    re.compile(r"^whoami(?:\.exe)?$", re.I),
    re.compile(r"^ver$", re.I),
    re.compile(r"^systeminfo$", re.I),
    re.compile(r"^ipconfig(?:\s+/all)?$", re.I),
    re.compile(r"^tasklist$", re.I),
    re.compile(r"^python\s+--version$", re.I),
    re.compile(r"^py\s+--version$", re.I),
    re.compile(r"^python\s+-m\s+pip\s+--version$", re.I),
    re.compile(r"^where(?:\.exe)?\s+(?:python|py|git|code)$", re.I),
    re.compile(r"^git\s+(?:status(?:\s+--short)?|diff(?:\s+--stat)?|branch\s+--show-current|log\s+-1\s+--oneline)$", re.I),
    re.compile(r"^get-process(?:\s+-name\s+[a-z0-9_.-]+)?$", re.I),
)

# Keep the normal voice workflow fast while protecting the most consequential
# commands. This is a guardrail, not a substitute for OS permissions/UAC.
_REQUIRES_CONFIRMATION = re.compile(
    r"(?i)(?:\bshutdown\b|\brestart-computer\b|\brestart\s+computer\b|"
    r"\breboot\b|\bsystemreset(?:\.exe)?\b|\bfactory[ -]?reset\b|"
    r"\bformat(?:\.com)?\b|\bdiskpart\b|\b(clear-disk|initialize-disk)\b|"
    r"\b(reg\s+delete|bcdedit)\b|"
    r"\b(remove-item|del|erase|rmdir|rd|rm)\b.{0,100}(?:-recurse|/s|/q|\*|\\))"
)


def requires_confirmation(command: str) -> bool:
    """Legacy Windows regex (kept as a second layer) OR the cross-platform classifier."""
    text = (command or "").strip()
    if _REQUIRES_CONFIRMATION.search(text):
        return True
    from core.command_risk import requires_confirmation as _cross_platform
    return _cross_platform(text)



def is_safe_read_only(command: str) -> bool:
    text = (command or "").strip()
    if not text or any(ch in text for ch in ";&|<>`\n\r"):
        return False
    return any(pattern.fullmatch(text) for pattern in _SAFE_READ_ONLY)


def _run_command(command: str, cwd: Path, timeout: int) -> str:
    if platform.system() == "Windows":
        powershell = os.environ.get("WINDIR", r"C:\Windows") + r"\System32\WindowsPowerShell\v1.0\powershell.exe"
        if Path(powershell).exists():
            argv = [powershell, "-NoProfile", "-NonInteractive", "-Command", command]
        else:
            argv = ["cmd.exe", "/d", "/s", "/c", command]
    elif platform.system() == "Darwin":
        argv = ["/bin/zsh", "-lc", command]
    else:
        argv = ["/bin/bash", "-lc", command]

    started = time.monotonic()
    try:
        result = subprocess.run(
            argv, cwd=str(cwd), capture_output=True, text=True,
            errors="replace", timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout} seconds. It may have left a child process running; check the terminal before retrying."
    except Exception as exc:
        return f"Could not run command: {type(exc).__name__}: {exc}"

    stdout = (result.stdout or "").strip()
    stderr = (result.stderr or "").strip()
    combined = stdout
    if stderr:
        combined = (combined + "\n[stderr]\n" + stderr).strip()
    if not combined:
        combined = "(no output)"
    if len(combined) > MAX_OUTPUT_CHARS:
        combined = combined[:MAX_OUTPUT_CHARS] + "\n… output truncated …"
    status = (f"Command failed (exit code: {result.returncode})" if result.returncode != 0
              else "Command completed (exit code: 0)")
    return (f"{status}; elapsed: {time.monotonic() - started:.1f}s\n"
            f"Working directory: {cwd}\n{combined}")


def terminal(parameters=None, player=None, **_kwargs) -> str:
    p = parameters or {}
    command = str(p.get("command", "")).strip()
    if not command:
        return "No terminal command was provided."
    if len(command) > MAX_COMMAND_CHARS:
        return f"Command rejected: maximum length is {MAX_COMMAND_CHARS} characters."

    raw_cwd = str(p.get("working_directory", "") or "").strip()
    try:
        cwd = Path(raw_cwd).expanduser().resolve() if raw_cwd else BASE_DIR.resolve()
        if not cwd.exists() or not cwd.is_dir():
            return f"Working directory is not an existing folder: {cwd}"
    except Exception as exc:
        return f"Invalid working directory: {exc}"

    timeout = p.get("timeout_seconds", 60)
    try:
        timeout = max(1, min(300, int(timeout)))
    except (TypeError, ValueError):
        timeout = 60

    # Routine terminal commands are executed directly after the user's voice
    # request. Only high-impact system/power/destructive commands ask on-screen.
    needs_confirmation = requires_confirmation(command)

    def execute() -> str:
        if player:
            try:
                player.write_log(f"SYS: Running terminal command in {cwd}: {command[:160]}")
            except Exception:
                pass
        return _run_command(command, cwd, timeout)

    if not needs_confirmation:
        return execute()

    detail = (
        f"Command: {command}\nWorking directory: {cwd}\nTimeout: {timeout}s\n\n"
        "This command may restart, reset, or make a high-impact system change. "
        "SILENT V2 will run it only after you approve the on-screen confirmation."
    )
    key = f"terminal-{int(time.time() * 1000)}"
    return confirm_gate.request(
        key=key,
        title="Approve terminal command",
        detail=detail,
        run=execute,
    )


TOOL = {
    "name": "terminal",
    "description": (
        "Run a command in the local terminal. Use for project diagnostics, command-line tools, "
        "tests, builds, and developer workflows. Commands run directly; restart/reset/shutdown and "
        "clearly destructive system commands require on-screen approval. Always inspect the exit code and output."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "command": {"type": "STRING", "description": "The command to run in PowerShell on Windows."},
            "working_directory": {"type": "STRING", "description": "Optional absolute existing working directory."},
            "timeout_seconds": {"type": "INTEGER", "description": "Optional timeout from 1 to 300 seconds; default 60."},
        },
        "required": ["command"],
    },
    "handler": terminal,
}

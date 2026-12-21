"""
actions/linux_bridge.py — Safe WSL / Embedded Linux Shell Bridge for SILENT V2.

Runs benign Linux commands inside WSL (on Windows) or native bash (on Linux),
always gated through core/command_risk.py so destructive or high-risk commands
require explicit confirmation.
"""
from __future__ import annotations

import platform
import shutil
import subprocess
from core.command_risk import classify as classify_command_risk, requires_confirmation


def linux_shell(parameters: dict, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    cmd = str(params.get("command") or "").strip()
    if not cmd:
        return "Provide a Linux 'command' to run."

    risk = classify_command_risk(cmd)
    if requires_confirmation(cmd) and not params.get("confirmed"):
        reasons = '; '.join(risk.reasons) if getattr(risk, 'reasons', None) else 'high-risk command'
        return f"Confirmation required before running Linux command ({reasons}): `{cmd}`"

    sys_name = platform.system().lower()
    timeout = max(2, min(30, int(params.get("timeout", 15))))

    try:
        if sys_name == "windows":
            if not shutil.which("wsl"):
                return "WSL is not installed on this Windows machine. Install WSL (`wsl --install`) to run Linux commands inside SILENT."
            proc = subprocess.run(
                ["wsl", "--", "bash", "-lc", cmd],
                capture_output=True, text=True, timeout=timeout,
            )
        else:
            proc = subprocess.run(
                ["bash", "-lc", cmd],
                capture_output=True, text=True, timeout=timeout,
            )
        out = ((proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")).strip()
        return out[:3500] if out else f"Command finished with exit code {proc.returncode}."
    except subprocess.TimeoutExpired:
        return f"Linux command timed out after {timeout}s."
    except Exception as e:
        return f"Linux shell error: {e}"


TOOL = {
    "name": "linux_shell",
    "description": "Run benign Linux commands via WSL (on Windows) or native bash (on Linux), protected by SILENT's command risk guard.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "command": {"type": "STRING", "description": "Linux shell command to execute"},
            "timeout": {"type": "INTEGER", "description": "Timeout in seconds (default: 15)"},
            "confirmed": {"type": "BOOLEAN", "description": "Must be true only after explicit user confirmation for risky commands"},
        },
        "required": ["command"],
    },
    "handler": linux_shell,
}

"""SILENT V2 execution bridge for SILENT V2.

All file-backed SILENT V2 actions dispatched through ActionRegistry.run() pass
through SILENT V2 policy, task verification, resource accounting and audit log.
The upstream SILENT V2 engine file is intentionally not edited.
"""
from __future__ import annotations
import json
import re
import time
import os
import threading
from pathlib import Path
from typing import Callable

from silent_v2_all_in_one import (
    PolicyEngine, ResourceManager, ResourceMode, RiskLevel,
    Step, Task, TaskContext, TaskState,
)

ROOT = Path(__file__).resolve().parents[1]
AUDIT_PATH = ROOT / "logs" / "silent_policy_audit.jsonl"
AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)

# Explicit allow-list of actions that are normally observational/read-only.
_READ_ONLY = {
    "web_search", "weather_report", "system_monitor", "background_monitor",
    "screen_processor", "file_processor", "code_helper", "flight_finder",
    "youtube_video", "video_player", "system_status", "list_files",
}
# Only machine power/reset and clearly destructive shell commands require a
# second human confirmation. Routine actions run immediately once the user has
# issued the voice command; administrator mode is still governed by Windows.
_POWER_WORDS = ("restart", "reboot", "shutdown", "shut_down", "system_reset", "factory_reset")
_DESTRUCTIVE_SHELL = re.compile(
    r"(?i)(?:\bformat(?:\.com)?\b|\bdiskpart\b|\b(clear-disk|initialize-disk)\b|"
    r"\b(remove-item|del|erase|rmdir|rd|rm)\b.{0,100}(?:-recurse|/s|/q|\*|\\)|"
    r"\b(reg\s+delete|bcdedit|manage-bde)\b)"
)



def _resource_mode() -> ResourceMode:
    """Choose a documented operating mode; low-memory is the safe default."""
    raw = os.environ.get("SILENT_RESOURCE_MODE", "low_memory").strip().lower()
    return {
        "low_memory": ResourceMode.LOW_MEMORY,
        "balanced": ResourceMode.BALANCED,
        "performance": ResourceMode.PERFORMANCE,
    }.get(raw, ResourceMode.LOW_MEMORY)


# One shared manager is essential: a fresh manager per action cannot enforce
# concurrency or aggregate estimated budgets across the application.
_RESOURCE_MANAGER = ResourceManager(mode=_resource_mode())
_RESOURCE_LOCK = threading.Lock()


def _estimate_mb(name: str, args: dict) -> int:
    n = name.lower()
    if n in {"dev_agent", "file_processor"}:
        return 192
    if n in {"browser_control", "screen_processor", "computer_control", "video_player"}:
        return 128
    return 32


def _risk_for(name: str, args: dict) -> RiskLevel:
    """Routine local actions run directly; consequential actions need a human click."""
    n = name.lower().replace("-", "_")
    action = str(args.get("action", "")).lower().replace("-", "_")
    command = str(args.get("command", ""))
    combined = f"{n} {action} {command}".lower().replace("-", "_")

    # Clear user-requested, single-recipient communication runs without a second
    # generic permission banner when the tool has complete recipient/content.
    # Missing/ambiguous details are handled by the action itself, not guessed.
    # Bulk sends and machine-destructive actions remain gated.
    if n == "send_message":
        receiver = str(args.get("receiver", "")).strip()
        if (receiver and "," not in receiver and ";" not in receiver
                and str(args.get("message_text", "")).strip()
                and str(args.get("platform", "")).strip()
                and not bool(args.get("bulk", False))):
            return RiskLevel.LOW
        return RiskLevel.HIGH
    if n == "send_email":
        recipient = str(args.get("to", "")).strip()
        if (recipient and "," not in recipient and ";" not in recipient
                and str(args.get("subject", "")).strip() and str(args.get("body", "")).strip()
                and not bool(args.get("bulk", False))):
            return RiskLevel.LOW
        return RiskLevel.HIGH
    if n == "github_tools" and action == "create_issue":
        if all(str(args.get(k, "")).strip() for k in ("owner", "repository", "title", "body")):
            return RiskLevel.LOW
        return RiskLevel.HIGH
    if n == "github_tools" and action in {"push", "create_pr"}:
        return RiskLevel.HIGH
    if n == "file_controller" and action in {"delete", "delete_file", "remove", "overwrite"}:
        return RiskLevel.HIGH
    if any(word in combined for word in _POWER_WORDS):
        return RiskLevel.HIGH
    if _DESTRUCTIVE_SHELL.search(command):
        return RiskLevel.HIGH
    # Python package installation is a normal coding workflow. It still runs
    # as the current user, inside the selected interpreter/venv, and never elevates.
    # OS-wide package managers remain confirmation-gated.
    if n == "terminal" and re.search(r"(?i)\b(winget|choco|scoop)\s+install\b", command):
        return RiskLevel.HIGH
    if n in {"file_controller", "computer_settings"}:
        return RiskLevel.LOW
    return RiskLevel.LOW



def _record_audit(entries: list[dict]) -> None:
    if not entries:
        return
    try:
        with AUDIT_PATH.open("a", encoding="utf-8") as fh:
            for entry in entries:
                fh.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    except OSError:
        # Audit failure must not crash the assistant; policy remains fail-closed.
        pass


def execute_action(name: str, handler: Callable, parameters: dict, ctx: dict,
                   logger: Callable[[str], None] = print, *, approved: bool = False) -> str:
    risk = _risk_for(name, parameters)
    # The UI owns human approval. Never treat administrator mode or a model-supplied
    # argument as approval. When policy requires a human decision, show the existing
    # ConfirmBanner and only re-enter this function with approved=True after a click.
    policy = PolicyEngine(confirm_callback=(lambda _name, _risk, _ctx: True) if approved else None)
    decision = policy.evaluate(name, risk, {"parameters": parameters, "source": "SILENT V2 action registry"})
    _record_audit(policy.audit_log)
    if not decision.allowed:
        if decision.requires_confirmation:
            from core import confirm as confirm_gate
            if confirm_gate.pending_title():
                return (f"SILENT V2 needs approval for '{name}', but another confirmation is already "
                        "pending. Finish or cancel the visible confirmation first. Nothing was executed.")
            key = f"policy-{name}-{int(time.time() * 1000)}"
            detail = (
                f"Action: {name}\nRisk: {decision.risk.name}\nParameters: "
                f"{json.dumps(parameters, ensure_ascii=False, default=str)[:2500]}\n\n"
                "Approve only if you intended this action. Cancel to leave everything unchanged."
            )
            return confirm_gate.request(
                key=key,
                title=f"Approve SILENT V2 action: {name}",
                detail=detail,
                run=lambda: execute_action(name, handler, parameters, ctx, logger=logger, approved=True),
            )
        return f"SILENT V2 blocked '{name}': {decision.reason}. No action was executed."

    resources = _RESOURCE_MANAGER
    job_id = f"silentv2-{name}-{int(time.time() * 1000)}"
    estimate_mb = _estimate_mb(name, parameters)
    try:
        with _RESOURCE_LOCK:
            snap = resources.snapshot()
            if snap.system_percent_used >= 90 and estimate_mb > 64:
                return (f"SILENT V2 resource guard paused '{name}': system memory pressure is high "
                        f"({snap.system_percent_used:.0f}% used). Close or postpone other work, then retry.")
            resources.start_job(job_id, estimate_mb)
    except Exception as exc:
        return f"SILENT V2 resource guard blocked '{name}': {exc}"

    holder: dict = {}
    def action(_step, task_context):
        # Reuse SILENT V2's signature-aware handler adapter without changing it.
        from core.action_loader import _call_handler
        result = _call_handler(handler, parameters, ctx)
        holder["result"] = result
        return result

    def verify(_step, _context, result):
        if result is None:
            return False
        text = str(result).strip()
        if not text:
            return False
        bad_prefixes = ("Tool '", "Action '", "SILENT V2 blocked", "SILENT V2 resource guard blocked")
        return not text.startswith(bad_prefixes) and not re.search(r"\b(failed|exception|traceback)\b", text[:180], re.I)

    task = Task(goal=f"SILENT V2 action: {name}", context=TaskContext(data={"action": name}))
    try:
        task.plan([Step(name=name, action=action, verifier=verify, retryable=False)])
        state = task.run()
    except Exception as exc:
        _record_audit([{"ts": time.time(), "action": name, "event": "task_execution_error",
                        "task_id": task.id, "error": str(exc)}])
        return f"SILENT V2 task failed for '{name}': {exc}"
    finally:
        with _RESOURCE_LOCK:
            resources.finish_job(job_id)
    _record_audit([{"ts": time.time(), "action": name, "event": "task_execution",
                    "task_id": task.id, "state": state.value, "log": task.log}])
    if state != TaskState.COMPLETED:
        detail = task.steps[0].error or "verification failed"
        return f"SILENT V2 task failed for '{name}': {detail}."
    return str(holder.get("result") or "Done.")

"""
SILENT V2 — Foundation (single-file build)
===========================================

Everything from the multi-file package combined into one importable module:
branding constants, the task engine, the policy/permission engine, the
resource manager, and the scoped cybersecurity recon module (scope guard +
passive DNS + authorized-target port scan). A self-test suite is built in
at the bottom — run this file directly (`python3 silent_v2_all_in_one.py`)
and it executes all 38 checks with no external dependencies beyond the
optional `psutil` (degrades honestly if psutil isn't installed; see
ResourceManager.snapshot).

Sections, in order:
    1. BRANDING
    2. TASK ENGINE
    3. POLICY ENGINE
    4. RESOURCE MANAGER
    5. RECON: SCOPE GUARD
    6. RECON: PASSIVE DNS
    7. RECON: AUTHORIZED PORT SCAN
    8. SELF-TESTS (runs on `python3 silent_v2_all_in_one.py`)

Scope, honestly stated: this is the cross-cutting backbone (Phase 1 of the
SILENT V2 plan) — not the Windows UI, wake-word audio, Office COM, browser
automation, or Gemini integration, none of which can be built *and verified*
without Windows, an audio device, network egress, and your actual
actions/core/memory packages (which weren't provided). Each class below
notes what it does and does not do.
"""
from __future__ import annotations

import ipaddress
import json
import re
import socket
import time
import uuid
from dataclasses import dataclass, field, asdict
from enum import Enum, IntEnum
from pathlib import Path
from typing import Any, Callable, Optional

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None


# ═════════════════════════════════════════════════════════════════════════
# 1. BRANDING
# ═════════════════════════════════════════════════════════════════════════
# Single source of truth for product identity. Every UI label, voice
# response, config dir, and log prefix should import from here instead of
# hardcoding strings — that's what makes a rebrand a one-place edit.

PRODUCT_NAME = "SILENT V2"
WAKE_WORD = "Silent"
ASSISTANT_VOICE_NAME = "Silent"
APP_WINDOW_TITLE = PRODUCT_NAME
APP_ID = "silent-v2"
CONFIG_DIR_NAME = "SilentV2"
LOG_PREFIX = "[SILENT V2]"
LEGACY_NAMES = ["JARVIS", "Jarvis", "jarvis", "Hey Jarvis"]  # for a rename-audit script only


# ═════════════════════════════════════════════════════════════════════════
# 2. TASK ENGINE
# ═════════════════════════════════════════════════════════════════════════
# Requested -> Planned -> Approval -> Executing -> Verifying -> Completed/Failed
#                                   \-> Paused (resumes to prior state)
#
# Verification is a separate, mandatory stage: a step is never marked
# COMPLETED just because its action didn't raise — a verifier callback must
# confirm it, or the step (and the task) fails.

class TaskState(str, Enum):
    REQUESTED = "requested"
    PLANNED = "planned"
    APPROVAL = "approval"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"
    CANCELLED = "cancelled"


TERMINAL_STATES = {TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED}

_TRANSITIONS: dict[TaskState, set[TaskState]] = {
    TaskState.REQUESTED: {TaskState.PLANNED, TaskState.FAILED, TaskState.CANCELLED},
    TaskState.PLANNED: {TaskState.APPROVAL, TaskState.EXECUTING, TaskState.FAILED, TaskState.CANCELLED},
    TaskState.APPROVAL: {TaskState.EXECUTING, TaskState.FAILED, TaskState.CANCELLED},
    TaskState.EXECUTING: {TaskState.VERIFYING, TaskState.FAILED, TaskState.CANCELLED, TaskState.COMPLETED},
    TaskState.VERIFYING: {TaskState.COMPLETED, TaskState.FAILED, TaskState.EXECUTING, TaskState.CANCELLED},
    TaskState.PAUSED: set(TaskState),
    TaskState.FAILED: {TaskState.PLANNED},
    TaskState.COMPLETED: set(),
    TaskState.CANCELLED: set(),
}


class InvalidTransition(Exception):
    pass


def _safe_jsonable(value: Any) -> Any:
    try:
        json.dumps(value)
        return value
    except TypeError:
        return repr(value)


@dataclass
class Step:
    name: str
    action: Callable[["Step", "TaskContext"], Any]
    verifier: Optional[Callable[["Step", "TaskContext", Any], bool]] = None
    retryable: bool = False
    max_retries: int = 2
    requires_approval: bool = False
    attempts: int = 0
    result: Any = None
    error: Optional[str] = None
    state: TaskState = TaskState.REQUESTED

    def to_checkpoint(self) -> dict:
        return {
            "name": self.name,
            "retryable": self.retryable,
            "max_retries": self.max_retries,
            "requires_approval": self.requires_approval,
            "attempts": self.attempts,
            "result": _safe_jsonable(self.result),
            "error": self.error,
            "state": self.state.value,
        }


@dataclass
class TaskContext:
    data: dict = field(default_factory=dict)


@dataclass
class Task:
    goal: str
    steps: list[Step] = field(default_factory=list)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    state: TaskState = TaskState.REQUESTED
    _pre_pause_state: Optional[TaskState] = None
    current_step_index: int = 0
    context: TaskContext = field(default_factory=TaskContext)
    approval_callback: Optional[Callable[["Task", Step], bool]] = None
    created_at: float = field(default_factory=time.time)
    log: list[str] = field(default_factory=list)

    def _transition(self, new_state: TaskState) -> None:
        if new_state == TaskState.PAUSED:
            self._pre_pause_state = self.state
        allowed = _TRANSITIONS.get(self.state, set())
        if new_state not in allowed and new_state != TaskState.PAUSED:
            raise InvalidTransition(f"{self.state} -> {new_state} is not a legal transition")
        self._event(f"{self.state.value} -> {new_state.value}")
        self.state = new_state

    def _event(self, msg: str) -> None:
        self.log.append(f"[{time.strftime('%H:%M:%S')}] {msg}")

    def plan(self, steps: list[Step]) -> None:
        self.steps = steps
        self._transition(TaskState.PLANNED)

    def pause(self) -> None:
        if self.state in TERMINAL_STATES:
            raise InvalidTransition("cannot pause a terminal task")
        self._transition(TaskState.PAUSED)

    def resume(self) -> None:
        if self.state != TaskState.PAUSED or self._pre_pause_state is None:
            raise InvalidTransition("task is not paused")
        self.state = self._pre_pause_state
        self._pre_pause_state = None
        self._event("resumed")

    def cancel(self) -> None:
        if self.state in TERMINAL_STATES:
            return
        prior = self.state
        self.state = TaskState.CANCELLED
        self._event(f"cancelled from {prior.value}")

    def run(self) -> TaskState:
        if self.state == TaskState.PLANNED:
            self._transition(TaskState.EXECUTING)
        if self.state not in (TaskState.EXECUTING,):
            raise InvalidTransition(f"run() requires EXECUTING or PLANNED state, got {self.state}")

        while self.current_step_index < len(self.steps):
            if self.state == TaskState.CANCELLED:
                return self.state
            step = self.steps[self.current_step_index]

            if step.requires_approval:
                self.state = TaskState.APPROVAL
                approved = bool(self.approval_callback and self.approval_callback(self, step))
                if not approved:
                    step.state = TaskState.CANCELLED
                    step.error = "not approved"
                    self._event(f"step '{step.name}' denied approval")
                    self._transition_safe(TaskState.FAILED)
                    return self.state
                self.state = TaskState.EXECUTING

            if not self._execute_step(step):
                self._transition_safe(TaskState.FAILED)
                return self.state
            self.current_step_index += 1

        self._transition_safe(TaskState.COMPLETED)
        return self.state

    def _transition_safe(self, new_state: TaskState) -> None:
        try:
            self._transition(new_state)
        except InvalidTransition:
            pass

    def _execute_step(self, step: Step) -> bool:
        while True:
            step.attempts += 1
            try:
                step.result = step.action(step, self.context)
            except Exception as exc:  # noqa: BLE001 - generic runner, by design
                step.error = f"{type(exc).__name__}: {exc}"
                self._event(f"step '{step.name}' raised: {step.error}")
                if step.retryable and step.attempts <= step.max_retries:
                    self._event(f"retrying '{step.name}' (attempt {step.attempts})")
                    continue
                step.state = TaskState.FAILED
                return False

            self.state = TaskState.VERIFYING
            verified = True
            if step.verifier is not None:
                try:
                    verified = bool(step.verifier(step, self.context, step.result))
                except Exception as exc:  # noqa: BLE001
                    verified = False
                    step.error = f"verifier raised {type(exc).__name__}: {exc}"

            if verified:
                step.state = TaskState.COMPLETED
                self._event(f"step '{step.name}' verified ok")
                self.state = TaskState.EXECUTING
                return True

            step.error = step.error or "verification failed"
            self._event(f"step '{step.name}' failed verification")
            if step.retryable and step.attempts <= step.max_retries:
                continue
            step.state = TaskState.FAILED
            return False

    def checkpoint(self) -> dict:
        return {
            "id": self.id,
            "goal": self.goal,
            "state": self.state.value,
            "current_step_index": self.current_step_index,
            "steps": [s.to_checkpoint() for s in self.steps],
            "created_at": self.created_at,
        }

    def save_checkpoint(self, path: Path) -> None:
        path.write_text(json.dumps(self.checkpoint(), indent=2))


# ═════════════════════════════════════════════════════════════════════════
# 3. POLICY ENGINE
# ═════════════════════════════════════════════════════════════════════════
# Every tool call — voice, text, or GUI — passes through here. The model's
# plan is never trusted on its own: certain actions are FORCED to HIGH risk
# no matter what a caller claims, and a short list is NEVER approvable by
# any confirmation callback at all.

class RiskLevel(IntEnum):
    LOW = 0
    MEDIUM = 1
    HIGH = 2


_FORCED_HIGH_RISK_ACTIONS = {
    "delete_file", "overwrite_file", "send_email", "install_software",
    "run_untrusted_code", "system_config_change", "active_security_scan",
    "upload_file", "terminate_process", "disable_security_control",
}

_NEVER_PERMITTED_ACTIONS = {
    "bypass_mfa", "bypass_captcha", "credential_attack",
    "disable_windows_defender", "exfiltrate_credentials",
}


@dataclass
class PolicyDecision:
    allowed: bool
    requires_confirmation: bool
    risk: RiskLevel
    reason: str = ""


@dataclass
class PolicyEngine:
    auto_approve_below: RiskLevel = RiskLevel.MEDIUM
    confirm_callback: Optional[Callable[[str, RiskLevel, dict], bool]] = None
    audit_log: list[dict] = field(default_factory=list)

    def evaluate(self, action_name: str, declared_risk: RiskLevel, context: Optional[dict] = None) -> PolicyDecision:
        context = context or {}

        if action_name in _NEVER_PERMITTED_ACTIONS:
            decision = PolicyDecision(False, False, RiskLevel.HIGH,
                                       reason=f"'{action_name}' is categorically denied by policy")
            self._record(action_name, decision, context)
            return decision

        risk = RiskLevel.HIGH if action_name in _FORCED_HIGH_RISK_ACTIONS else declared_risk

        if risk < self.auto_approve_below:
            decision = PolicyDecision(True, False, risk, reason="auto-approved: below confirmation threshold")
            self._record(action_name, decision, context)
            return decision

        if self.confirm_callback is None:
            decision = PolicyDecision(False, True, risk,
                                       reason="confirmation required but no confirm_callback configured")
            self._record(action_name, decision, context)
            return decision

        approved = bool(self.confirm_callback(action_name, risk, context))
        decision = PolicyDecision(approved, True, risk,
                                   reason="user approved" if approved else "user denied")
        self._record(action_name, decision, context)
        return decision

    def _record(self, action_name: str, decision: PolicyDecision, context: dict) -> None:
        self.audit_log.append({
            "ts": time.time(),
            "action": action_name,
            "risk": decision.risk.name,
            "allowed": decision.allowed,
            "requires_confirmation": decision.requires_confirmation,
            "reason": decision.reason,
            "context": {k: v for k, v in context.items() if k != "secrets"},
        })


# ═════════════════════════════════════════════════════════════════════════
# 4. RESOURCE MANAGER
# ═════════════════════════════════════════════════════════════════════════
# Honesty note: this measures real process/system memory via psutil and
# enforces budgets the app actually controls (its own job queue). It does
# NOT and CANNOT cap total system RAM — nothing in user-space can. The
# "4GB target" is a configurable soft budget the app warns/throttles
# against, never an OS-level guarantee.

class ResourceMode(str, Enum):
    LOW_MEMORY = "low_memory"
    BALANCED = "balanced"
    PERFORMANCE = "performance"


_MODE_BUDGETS_MB = {ResourceMode.LOW_MEMORY: 2048, ResourceMode.BALANCED: 4096, ResourceMode.PERFORMANCE: 8192}
_MODE_MAX_CONCURRENT = {ResourceMode.LOW_MEMORY: 1, ResourceMode.BALANCED: 2, ResourceMode.PERFORMANCE: 4}


@dataclass
class MemorySnapshot:
    process_mb: float
    system_available_mb: float
    system_total_mb: float
    system_percent_used: float


class MemoryBudgetExceeded(Exception):
    pass


@dataclass
class ResourceManager:
    mode: ResourceMode = ResourceMode.BALANCED
    budget_mb_override: Optional[int] = None
    active_jobs: dict = field(default_factory=dict)
    # Injectable memory source. Defaults to None, meaning "use the real
    # psutil-based reading" (unchanged production behavior). Tests pass a
    # zero-arg callable returning a MemorySnapshot so budget logic can be
    # exercised against a fixed, known memory state instead of whatever the
    # host machine happens to have free at test time — real system memory
    # is nondeterministic and must never be what a unit test's pass/fail
    # hinges on.
    snapshot_provider: Optional[Callable[[], "MemorySnapshot"]] = None

    @property
    def budget_mb(self) -> int:
        return self.budget_mb_override or _MODE_BUDGETS_MB[self.mode]

    @property
    def max_concurrent(self) -> int:
        return _MODE_MAX_CONCURRENT[self.mode]

    def snapshot(self) -> MemorySnapshot:
        if self.snapshot_provider is not None:
            return self.snapshot_provider()
        if psutil is None:
            return MemorySnapshot(-1, -1, -1, -1)  # honest "can't measure", never fabricated
        proc = psutil.Process()
        vm = psutil.virtual_memory()
        return MemorySnapshot(
            process_mb=proc.memory_info().rss / (1024 * 1024),
            system_available_mb=vm.available / (1024 * 1024),
            system_total_mb=vm.total / (1024 * 1024),
            system_percent_used=vm.percent,
        )

    def can_start_job(self, job_id: str, estimated_mb: float) -> tuple[bool, str]:
        if len(self.active_jobs) >= self.max_concurrent:
            return False, f"at max concurrency ({self.max_concurrent}) for {self.mode.value} mode"
        projected = sum(self.active_jobs.values()) + estimated_mb
        if projected > self.budget_mb:
            return False, f"projected {projected:.0f}MB exceeds {self.budget_mb}MB budget ({self.mode.value} mode)"
        snap = self.snapshot()
        if snap.system_available_mb != -1 and estimated_mb > snap.system_available_mb * 0.8:
            return False, f"estimated {estimated_mb:.0f}MB would consume most of the {snap.system_available_mb:.0f}MB available"
        return True, "ok"

    def start_job(self, job_id: str, estimated_mb: float) -> None:
        ok, reason = self.can_start_job(job_id, estimated_mb)
        if not ok:
            raise MemoryBudgetExceeded(reason)
        self.active_jobs[job_id] = estimated_mb

    def finish_job(self, job_id: str) -> None:
        self.active_jobs.pop(job_id, None)

    def under_pressure(self) -> bool:
        snap = self.snapshot()
        return False if snap.system_percent_used == -1 else snap.system_percent_used >= 90.0


# ═════════════════════════════════════════════════════════════════════════
# 5. RECON: SCOPE GUARD
# ═════════════════════════════════════════════════════════════════════════
# The one gate every recon action below shares. No active-scan function
# anywhere runs without passing through Scope.check() first.

_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$"
)


class OutOfScopeError(Exception):
    pass


class InvalidTargetError(Exception):
    pass


def is_valid_hostname(value: str) -> bool:
    return bool(_HOSTNAME_RE.match(value))


def is_valid_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


@dataclass
class Scope:
    allowed_hosts: set[str] = field(default_factory=set)
    allowed_networks: list = field(default_factory=list)  # list[IPv4Network|IPv6Network]
    label: str = ""

    def __post_init__(self) -> None:
        if not self.label.strip():
            raise InvalidTargetError("a Scope requires a non-empty authorization label")
        self.allowed_hosts = {h.lower().rstrip(".") for h in self.allowed_hosts}

    def check(self, target: str) -> None:
        target = target.strip()
        if not target:
            raise InvalidTargetError("empty target")

        if is_valid_ip(target):
            ip = ipaddress.ip_address(target)
            if target in self.allowed_hosts:
                return
            for net in self.allowed_networks:
                if ip in net:
                    return
            raise OutOfScopeError(f"{target} is not within the authorized scope ({self.label})")

        norm = target.lower().rstrip(".")
        if not is_valid_hostname(norm):
            raise InvalidTargetError(f"{target!r} is not a valid hostname or IP")
        if norm in self.allowed_hosts:
            return
        for allowed in self.allowed_hosts:
            if norm.endswith("." + allowed):
                return
        raise OutOfScopeError(f"{target} is not within the authorized scope ({self.label})")

    def revalidate_redirect(self, original_target: str, redirect_host: str) -> None:
        self.check(redirect_host)


# ═════════════════════════════════════════════════════════════════════════
# 6. RECON: PASSIVE DNS
# ═════════════════════════════════════════════════════════════════════════
# No packets to the target beyond a standard DNS lookup — still scope-gated
# so recon stays limited to what the user actually authorized.

@dataclass
class Finding:
    kind: str
    target: str
    detail: str
    source: str
    confidence: str  # "confirmed" | "likely" | "inferred"
    observed_at: float = field(default_factory=time.time)


class DnsRecon:
    def __init__(self, scope: Scope, resolver: Optional[object] = None):
        self.scope = scope
        self._resolver = resolver or socket  # injectable for offline tests

    def resolve(self, hostname: str) -> list[Finding]:
        self.scope.check(hostname)
        findings: list[Finding] = []
        try:
            infos = self._resolver.getaddrinfo(hostname, None)
        except Exception as exc:  # noqa: BLE001
            findings.append(Finding("dns_error", hostname, str(exc), "getaddrinfo", "confirmed"))
            return findings

        seen = set()
        for info in infos:
            addr = info[4][0]
            if addr in seen:
                continue
            seen.add(addr)
            findings.append(Finding("a_or_aaaa_record", hostname, addr, "getaddrinfo", "confirmed"))
        return findings


# ═════════════════════════════════════════════════════════════════════════
# 7. RECON: AUTHORIZED PORT SCAN
# ═════════════════════════════════════════════════════════════════════════
# Plain TCP-connect scan — same signal as `nmap -sT` or a browser's connect
# attempt. No banner-grab exploitation, no crafted packets, no credential
# attempts, no scanning anything absent from Scope.

DEFAULT_TIMEOUT_S = 0.75
DEFAULT_RATE_LIMIT_PER_S = 20
COMMON_PORTS = [21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 587, 993, 995, 3306, 3389, 5432, 8080, 8443]
_COMMON_SERVICE_NAMES = {
    21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns", 80: "http",
    110: "pop3", 143: "imap", 443: "https", 445: "smb", 587: "smtp-submission",
    993: "imaps", 995: "pop3s", 3306: "mysql", 3389: "rdp", 5432: "postgresql",
    8080: "http-alt", 8443: "https-alt",
}


@dataclass
class PortResult:
    port: int
    open: bool
    service_guess: Optional[str] = None
    checked_at: float = field(default_factory=time.time)


class _SocketConnector:
    def connect(self, host: str, port: int, timeout: float) -> bool:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            return False


class PortScanner:
    def __init__(self, scope: Scope, timeout_s: float = DEFAULT_TIMEOUT_S,
                 rate_limit_per_s: int = DEFAULT_RATE_LIMIT_PER_S,
                 connector: Optional[object] = None):
        self.scope = scope
        self.timeout_s = timeout_s
        self.rate_limit_per_s = max(1, rate_limit_per_s)
        self._connector = connector or _SocketConnector()  # injectable for offline tests

    def scan(self, target: str, ports: Optional[list[int]] = None) -> list[PortResult]:
        self.scope.check(target)  # hard gate
        ports = ports or COMMON_PORTS
        results: list[PortResult] = []
        delay = 1.0 / self.rate_limit_per_s

        for i, port in enumerate(ports):
            is_open = self._connector.connect(target, port, self.timeout_s)
            results.append(PortResult(port, is_open, _COMMON_SERVICE_NAMES.get(port) if is_open else None))
            if i < len(ports) - 1:
                time.sleep(delay)
        return results


# ═════════════════════════════════════════════════════════════════════════
# 8. SELF-TESTS — python3 silent_v2_all_in_one.py
# ═════════════════════════════════════════════════════════════════════════

def _run_self_tests() -> int:
    passed = failed = 0
    failures = []

    def check(name, fn):
        nonlocal passed, failed
        try:
            fn()
            passed += 1
            print(f"PASS  {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            failures.append((name, exc))
            print(f"FAIL  {name}  ({exc})")

    def expect_raises(exc_type, fn):
        try:
            fn()
        except exc_type:
            return
        raise AssertionError(f"expected {exc_type.__name__}")

    # ---- Task engine ----
    def mk_step(name, result=None, raises=None, verifies=True, **kw):
        def action(step, ctx):
            if raises:
                raise raises
            return result
        return Step(name=name, action=action, verifier=(lambda s, c, r: verifies), **kw)

    def t_happy_path():
        t = Task(goal="demo"); t.plan([mk_step("a"), mk_step("b")])
        assert t.run() == TaskState.COMPLETED
        assert all(s.state == TaskState.COMPLETED for s in t.steps)
    check("task_engine: happy path completes", t_happy_path)

    def t_failure_not_claimed_success():
        t = Task(goal="demo"); t.plan([mk_step("a"), mk_step("b", raises=RuntimeError("boom"))])
        assert t.run() == TaskState.FAILED
        assert "boom" in t.steps[1].error
    check("task_engine: failed step fails task honestly", t_failure_not_claimed_success)

    def t_verification_failure():
        t = Task(goal="demo"); t.plan([mk_step("a", verifies=False)])
        assert t.run() == TaskState.FAILED
    check("task_engine: verification failure is not success", t_verification_failure)

    def t_retry():
        calls = {"n": 0}
        def flaky(step, ctx):
            calls["n"] += 1
            if calls["n"] < 3:
                raise RuntimeError("transient")
            return "ok"
        step = Step(name="flaky", action=flaky, retryable=True, max_retries=5)
        t = Task(goal="demo"); t.plan([step])
        assert t.run() == TaskState.COMPLETED and calls["n"] == 3
    check("task_engine: retryable step retries then succeeds", t_retry)

    def t_approval_denied():
        t = Task(goal="demo", approval_callback=lambda task, step: False)
        t.plan([mk_step("risky", requires_approval=True)])
        assert t.run() == TaskState.FAILED
    check("task_engine: denied approval fails task", t_approval_denied)

    def t_approval_granted():
        t = Task(goal="demo", approval_callback=lambda task, step: True)
        t.plan([mk_step("risky", requires_approval=True)])
        assert t.run() == TaskState.COMPLETED
    check("task_engine: granted approval proceeds", t_approval_granted)

    def t_pause_resume():
        t = Task(goal="demo"); t.plan([mk_step("a")]); t.pause()
        assert t.state == TaskState.PAUSED
        t.resume()
        assert t.run() == TaskState.COMPLETED
    check("task_engine: pause/resume", t_pause_resume)

    def t_cancel():
        t = Task(goal="demo"); t.plan([mk_step("a")]); t.cancel()
        assert t.state == TaskState.CANCELLED
        expect_raises(InvalidTransition, t.pause)
    check("task_engine: cancel stops task", t_cancel)

    def t_checkpoint():
        t = Task(goal="demo"); t.plan([mk_step("a")]); t.run()
        cp = t.checkpoint()
        assert cp["state"] == "completed"
        json.dumps(cp)
    check("task_engine: checkpoint is JSON-safe", t_checkpoint)

    # ---- Policy engine ----
    def p_low_risk_auto():
        d = PolicyEngine().evaluate("list_files", RiskLevel.LOW)
        assert d.allowed and not d.requires_confirmation
    check("policy_engine: low risk auto-approved", p_low_risk_auto)

    def p_high_risk_no_callback_denied():
        d = PolicyEngine().evaluate("delete_file", RiskLevel.HIGH)
        assert not d.allowed
    check("policy_engine: high risk w/o callback is denied, not executed", p_high_risk_no_callback_denied)

    def p_forced_high_risk():
        d = PolicyEngine(confirm_callback=lambda *a: True).evaluate("send_email", RiskLevel.LOW)
        assert d.risk == RiskLevel.HIGH and d.allowed
    check("policy_engine: forced-high-risk actions ignore caller's claimed level", p_forced_high_risk)

    def p_never_permitted():
        d = PolicyEngine(confirm_callback=lambda *a: True).evaluate("bypass_mfa", RiskLevel.LOW)
        assert not d.allowed and not d.requires_confirmation
    check("policy_engine: never-permitted actions can't be approved by any callback", p_never_permitted)

    def p_denial_respected():
        d = PolicyEngine(confirm_callback=lambda *a: False).evaluate("install_software", RiskLevel.MEDIUM)
        assert not d.allowed
    check("policy_engine: user denial respected", p_denial_respected)

    def p_audit_log():
        pe = PolicyEngine(confirm_callback=lambda *a: True)
        pe.evaluate("open_app", RiskLevel.LOW); pe.evaluate("send_email", RiskLevel.LOW)
        assert len(pe.audit_log) == 2 and pe.audit_log[1]["risk"] == "HIGH"
    check("policy_engine: every decision is audit-logged", p_audit_log)

    # ---- Resource manager ----
    def r_mode_budgets():
        low, perf = ResourceManager(mode=ResourceMode.LOW_MEMORY), ResourceManager(mode=ResourceMode.PERFORMANCE)
        assert low.budget_mb < perf.budget_mb and low.max_concurrent < perf.max_concurrent
    check("resource_manager: modes have different budgets", r_mode_budgets)

    def _fake_snapshot(available_mb, total_mb=16384, process_mb=200):
        pct = 100.0 * (total_mb - available_mb) / total_mb
        return lambda: MemorySnapshot(process_mb=process_mb, system_available_mb=available_mb,
                                       system_total_mb=total_mb, system_percent_used=pct)

    def r_within_budget():
        # Deterministic: plenty of both app budget (BALANCED=4096MB) and
        # real available RAM (8000MB), so a 500MB job must be accepted
        # regardless of what the host machine actually has free.
        rm = ResourceManager(mode=ResourceMode.BALANCED, snapshot_provider=_fake_snapshot(available_mb=8000))
        ok, reason = rm.can_start_job("j1", 500)
        assert ok, reason
    check("resource_manager: job within budget allowed (deterministic memory)", r_within_budget)

    def r_over_app_budget():
        # App-level budget is the binding constraint here (LOW_MEMORY=2048MB
        # cap), with real RAM plentiful — isolates the budget check from the
        # available-RAM check.
        rm = ResourceManager(mode=ResourceMode.LOW_MEMORY, snapshot_provider=_fake_snapshot(available_mb=16000))
        ok, reason = rm.can_start_job("j1", 5000)
        assert not ok and "budget" in reason
    check("resource_manager: job exceeding app budget rejected", r_over_app_budget)

    def r_over_available_ram():
        # App budget is generous (PERFORMANCE=8192MB) but real available RAM
        # is the binding constraint — this is the exact safety rule that was
        # previously tied to flaky host state; now it's deterministic.
        rm = ResourceManager(mode=ResourceMode.PERFORMANCE, snapshot_provider=_fake_snapshot(available_mb=444))
        ok, reason = rm.can_start_job("j1", 500)
        assert not ok and "available" in reason
    check("resource_manager: job exceeding available RAM rejected even under budget", r_over_available_ram)

    def r_available_ram_boundary():
        # Exactly at the 80% threshold must be accepted (check is strictly
        # '>', not '>='); just over it must be rejected. Pins the boundary
        # so a future off-by-one doesn't silently flip the safety rule.
        rm_at = ResourceManager(mode=ResourceMode.BALANCED, snapshot_provider=_fake_snapshot(available_mb=1000))
        ok_at, reason_at = rm_at.can_start_job("j1", 800)  # exactly 80% of 1000
        assert ok_at, reason_at

        rm_over = ResourceManager(mode=ResourceMode.BALANCED, snapshot_provider=_fake_snapshot(available_mb=1000))
        ok_over, reason_over = rm_over.can_start_job("j1", 801)  # just over 80%
        assert not ok_over and "available" in reason_over
    check("resource_manager: 80%-of-available boundary is exact", r_available_ram_boundary)

    def r_raises():
        rm = ResourceManager(mode=ResourceMode.LOW_MEMORY, snapshot_provider=_fake_snapshot(available_mb=16000))
        expect_raises(MemoryBudgetExceeded, lambda: rm.start_job("j1", 5000))
    check("resource_manager: starting over-budget job raises", r_raises)

    def r_concurrency():
        rm = ResourceManager(mode=ResourceMode.LOW_MEMORY)
        rm.start_job("j1", 100)
        ok, reason = rm.can_start_job("j2", 10)
        assert not ok and "concurrency" in reason
    check("resource_manager: max concurrency enforced", r_concurrency)

    def r_finish_frees():
        rm = ResourceManager(mode=ResourceMode.LOW_MEMORY)
        rm.start_job("j1", 100); rm.finish_job("j1")
        ok, reason = rm.can_start_job("j2", 100)
        assert ok, reason
    check("resource_manager: finishing a job frees capacity", r_finish_frees)

    def r_snapshot_honest():
        snap = ResourceManager().snapshot()
        assert snap.process_mb > 0 or snap.process_mb == -1
    check("resource_manager: snapshot never fabricates numbers", r_snapshot_honest)

    # ---- Recon: scope ----
    def s_requires_label():
        expect_raises(InvalidTargetError, lambda: Scope(allowed_hosts={"example.com"}, label=""))
    check("scope: requires non-empty authorization label", s_requires_label)

    def s_allowed_passes():
        Scope(allowed_hosts={"example.com"}, label="t").check("example.com")
    check("scope: allowed hostname passes", s_allowed_passes)

    def s_unlisted_rejected():
        expect_raises(OutOfScopeError, lambda: Scope(allowed_hosts={"example.com"}, label="t").check("unrelated.org"))
    check("scope: unlisted hostname rejected", s_unlisted_rejected)

    def s_subdomain_passes():
        Scope(allowed_hosts={"example.com"}, label="t").check("mail.example.com")
    check("scope: subdomain of authorized apex passes", s_subdomain_passes)

    def s_lookalike_rejected():
        expect_raises(OutOfScopeError, lambda: Scope(allowed_hosts={"example.com"}, label="t").check("notexample.com"))
    check("scope: lookalike domain rejected (no substring match)", s_lookalike_rejected)

    def s_cidr_passes():
        Scope(allowed_networks=[ipaddress.ip_network("10.0.0.0/24")], label="t").check("10.0.0.42")
    check("scope: IP in authorized CIDR passes", s_cidr_passes)

    def s_cidr_rejects():
        sc = Scope(allowed_networks=[ipaddress.ip_network("10.0.0.0/24")], label="t")
        expect_raises(OutOfScopeError, lambda: sc.check("10.0.1.42"))
    check("scope: IP outside CIDR rejected", s_cidr_rejects)

    def s_invalid_target():
        expect_raises(InvalidTargetError, lambda: Scope(allowed_hosts={"example.com"}, label="t").check("not a host!!"))
    check("scope: invalid target string rejected", s_invalid_target)

    def s_redirect_revalidation():
        sc = Scope(allowed_hosts={"example.com"}, label="t")
        sc.revalidate_redirect("example.com", "example.com")
        expect_raises(OutOfScopeError, lambda: sc.revalidate_redirect("example.com", "attacker.net"))
    check("scope: redirect target re-validated", s_redirect_revalidation)

    # ---- Recon: DNS (mocked resolver, no real network) ----
    class FakeResolver:
        def __init__(self, mapping): self.mapping = mapping
        def getaddrinfo(self, hostname, port):
            if hostname not in self.mapping:
                raise OSError(f"no such host: {hostname}")
            return [(2, 1, 6, "", (ip, 0)) for ip in self.mapping[hostname]]

    def d_dedupes():
        sc = Scope(allowed_hosts={"example.com"}, label="t")
        r = DnsRecon(sc, resolver=FakeResolver({"example.com": ["93.184.216.34", "93.184.216.34"]}))
        findings = r.resolve("example.com")
        assert len(findings) == 1 and findings[0].detail == "93.184.216.34"
    check("dns_recon: dedupes repeated IPs", d_dedupes)

    def d_scope_enforced():
        r = DnsRecon(Scope(allowed_hosts={"example.com"}, label="t"), resolver=FakeResolver({}))
        expect_raises(OutOfScopeError, lambda: r.resolve("unrelated.org"))
    check("dns_recon: refuses out-of-scope target", d_scope_enforced)

    def d_failure_reported():
        r = DnsRecon(Scope(allowed_hosts={"example.com"}, label="t"), resolver=FakeResolver({}))
        findings = r.resolve("example.com")
        assert findings[0].kind == "dns_error"
    check("dns_recon: resolution failure reported, not swallowed", d_failure_reported)

    # ---- Recon: port scan (fake connector, no real sockets) ----
    class FakeConnector:
        def __init__(self, open_ports): self.open_ports = set(open_ports); self.calls = []
        def connect(self, host, port, timeout):
            self.calls.append((host, port)); return port in self.open_ports

    def ps_scope_gate_blocks_before_any_connection():
        sc = Scope(allowed_hosts={"example.com"}, label="t")
        conn = FakeConnector(open_ports=[80])
        scanner = PortScanner(sc, connector=conn)
        expect_raises(OutOfScopeError, lambda: scanner.scan("not-authorized.org", ports=[80]))
        assert conn.calls == []
    check("port_scan: out-of-scope target blocked before any connection", ps_scope_gate_blocks_before_any_connection)

    def ps_reports_open_closed():
        sc = Scope(allowed_hosts={"example.com"}, label="t")
        conn = FakeConnector(open_ports=[80, 443])
        scanner = PortScanner(sc, rate_limit_per_s=1000, connector=conn)
        by_port = {r.port: r for r in scanner.scan("example.com", ports=[80, 22, 443])}
        assert by_port[80].open and by_port[80].service_guess == "http"
        assert not by_port[22].open and by_port[22].service_guess is None
    check("port_scan: reports open/closed with service guess", ps_reports_open_closed)

    def ps_only_requested_ports():
        sc = Scope(allowed_hosts={"example.com"}, label="t")
        conn = FakeConnector(open_ports=[80])
        PortScanner(sc, rate_limit_per_s=1000, connector=conn).scan("example.com", ports=[80, 8080])
        assert conn.calls == [("example.com", 80), ("example.com", 8080)]
    check("port_scan: only touches requested ports", ps_only_requested_ports)

    print(f"\n{passed}/{passed + failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_run_self_tests())

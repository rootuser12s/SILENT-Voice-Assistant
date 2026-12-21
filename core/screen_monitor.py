"""
SILENT V2 — Real-Time Continuous Screen Monitoring & Visual Self-Correcting Task Operator.

Provides:
1. RealtimeScreenMonitor:
   - Low-CPU background screen capture loop (default ~1.2 FPS) with frame-diff change detection.
   - Thread-safe latest frame cache (JPEG bytes, dimensions, change ratio, sequence counter).
   - Coordinate-grid overlay generator so vision models locate buttons/fields accurately.
   - Frame subscriber callbacks so Gemini Live and multi-provider chat receive live screen updates.

2. ScreenTaskOperator:
   - Observe -> Plan -> Act -> Verify -> Self-Correct execution loop.
   - Uses full mouse/keyboard controls (actions/computer_control.py) with PyAutoGUI FAILSAFE
     and an immediate emergency-stop Event.
   - Detects when a click/keystroke did not produce the expected visual change and feeds that
     diagnostic into the next step so SILENT can inspect mid-task and correct itself.
"""
from __future__ import annotations

import base64
import io
import json
import re
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np

try:
    import PIL.Image
    import PIL.ImageDraw
    import PIL.ImageFont
    _PIL = True
except ImportError:
    _PIL = False

try:
    import mss
    _MSS = True
except ImportError:
    _MSS = False


@dataclass
class ScreenFrame:
    seq_id: int
    timestamp: float
    width: int
    height: int
    jpeg_bytes: bytes
    change_ratio: float
    thumb_gray: Optional[np.ndarray] = None


def _compute_frame_diff(prev_thumb: Optional[np.ndarray], curr_thumb: np.ndarray) -> float:
    """Return normalized mean absolute pixel difference in [0.0, 1.0]."""
    if prev_thumb is None or prev_thumb.shape != curr_thumb.shape:
        return 1.0
    diff = np.abs(curr_thumb.astype(np.float32) - prev_thumb.astype(np.float32))
    return float(np.mean(diff) / 255.0)


def annotate_coordinate_grid(pil_img: "PIL.Image.Image", step_pct: int = 10) -> "PIL.Image.Image":
    """
    Overlay a subtle semi-transparent pixel-coordinate grid onto a copy of `pil_img`
    so vision models can pinpoint exact (x, y) button coordinates reliably.
    """
    if not _PIL:
        return pil_img
    img = pil_img.convert("RGBA")
    overlay = PIL.Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = PIL.ImageDraw.Draw(overlay)
    w, h = img.size

    for pct in range(step_pct, 100, step_pct):
        x = int(round(w * pct / 100.0))
        y = int(round(h * pct / 100.0))
        draw.line([(x, 0), (x, h)], fill=(0, 230, 255, 55), width=1)
        draw.line([(0, y), (w, y)], fill=(0, 230, 255, 55), width=1)
        draw.rectangle([(x + 2, 2), (x + 42, 16)], fill=(5, 14, 24, 155))
        draw.text((x + 4, 3), str(x), fill=(170, 250, 255, 220))
        draw.rectangle([(2, y + 2), (42, y + 16)], fill=(5, 14, 24, 155))
        draw.text((4, y + 3), str(y), fill=(170, 250, 255, 220))

    merged = PIL.Image.alpha_composite(img, overlay).convert("RGB")
    return merged


class RealtimeScreenMonitor:
    """Continuous low-overhead screen watcher with change detection and live subscribers."""

    def __init__(
        self,
        fps: float = 1.2,
        max_width: int = 1280,
        max_height: int = 720,
        jpeg_quality: int = 75,
        change_threshold: float = 0.008,
        capture_fn: Optional[Callable[[], "PIL.Image.Image"]] = None,
    ):
        self._fps = max(0.25, min(5.0, float(fps)))
        self._max_w = int(max_width)
        self._max_h = int(max_height)
        self._jpeg_q = int(jpeg_quality)
        self._change_threshold = float(change_threshold)
        self._capture_fn = capture_fn

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._running = False

        self._seq_id = 0
        self._latest_frame: Optional[ScreenFrame] = None
        self._last_error: str = ""
        self._started_at: float = 0.0
        self._subscribers: list[Callable[[ScreenFrame], None]] = []

    @property
    def is_running(self) -> bool:
        with self._lock:
            return bool(self._running)

    def register_callback(self, cb: Callable[[ScreenFrame], None]) -> None:
        with self._lock:
            if cb not in self._subscribers:
                self._subscribers.append(cb)

    def unregister_callback(self, cb: Callable[[ScreenFrame], None]) -> None:
        with self._lock:
            if cb in self._subscribers:
                self._subscribers.remove(cb)

    def _grab_pil_image(self) -> "PIL.Image.Image":
        if self._capture_fn is not None:
            return self._capture_fn()
        if not _PIL:
            raise RuntimeError("Pillow (PIL) is required for screen monitoring.")
        if _MSS:
            with mss.mss() as sct:
                monitors = sct.monitors
                target = monitors[1] if len(monitors) > 1 else monitors[0]
                shot = sct.grab(target)
                return PIL.Image.frombytes("RGB", shot.size, shot.rgb)
        import pyautogui
        return pyautogui.screenshot().convert("RGB")

    def capture_once(self, with_grid: bool = False) -> ScreenFrame:
        """Capture a single fresh screen frame immediately (works even when background loop is paused)."""
        raw_img = self._grab_pil_image().convert("RGB")
        orig_w, orig_h = raw_img.size

        # Fast 96x54 grayscale thumbnail for frame-diff change detection
        thumb = np.asarray(raw_img.resize((96, 54)).convert("L"), dtype=np.uint8)

        img_out = raw_img.copy()
        if with_grid:
            img_out = annotate_coordinate_grid(img_out)
        img_out.thumbnail((self._max_w, self._max_h), PIL.Image.BILINEAR)
        buf = io.BytesIO()
        img_out.save(buf, format="JPEG", quality=self._jpeg_q)
        jpeg_bytes = buf.getvalue()

        with self._lock:
            prev_thumb = self._latest_frame.thumb_gray if self._latest_frame is not None else None
            delta = _compute_frame_diff(prev_thumb, thumb)
            self._seq_id += 1
            frame = ScreenFrame(
                seq_id=self._seq_id,
                timestamp=time.time(),
                width=orig_w,
                height=orig_h,
                jpeg_bytes=jpeg_bytes,
                change_ratio=delta,
                thumb_gray=thumb,
            )
            self._latest_frame = frame
            self._last_error = ""
        return frame

    def start(self, fps: Optional[float] = None) -> str:
        with self._lock:
            if fps is not None:
                self._fps = max(0.25, min(5.0, float(fps)))
            if self._running and self._thread and self._thread.is_alive():
                return f"Real-time screen monitoring is already active ({self._fps:.1f} FPS)."
            self._stop_event.clear()
            self._running = True
            self._started_at = time.time()
            self._last_error = ""
            self._thread = threading.Thread(
                target=self._loop,
                name="SilentRealtimeScreenMonitor",
                daemon=True,
            )
            self._thread.start()
        return f"Real-time screen monitoring started ({self._fps:.1f} FPS)."

    def stop(self) -> str:
        with self._lock:
            was_running = self._running
            self._running = False
            self._stop_event.set()
            t = self._thread
        if t and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=2.0)
        return "Real-time screen monitoring stopped." if was_running else "Real-time screen monitoring was already off."

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            t0 = time.monotonic()
            try:
                frame = self.capture_once(with_grid=False)
                if frame.seq_id == 1 or frame.change_ratio >= self._change_threshold:
                    with self._lock:
                        subs = list(self._subscribers)
                    for cb in subs:
                        try:
                            cb(frame)
                        except Exception:
                            pass
            except Exception as e:
                with self._lock:
                    self._last_error = str(e)
            interval = 1.0 / max(0.25, self._fps)
            elapsed = time.monotonic() - t0
            wait_s = max(0.05, interval - elapsed)
            self._stop_event.wait(wait_s)

    def get_latest_frame(self) -> Optional[ScreenFrame]:
        with self._lock:
            return self._latest_frame

    def get_status(self) -> dict:
        with self._lock:
            f = self._latest_frame
            return {
                "running": bool(self._running),
                "fps": self._fps,
                "frames_captured": self._seq_id,
                "width": f.width if f else 0,
                "height": f.height if f else 0,
                "last_change_ratio": round(f.change_ratio, 4) if f else 0.0,
                "last_frame_age_sec": round(time.time() - f.timestamp, 2) if f else None,
                "last_error": self._last_error,
            }


_MONITOR_LOCK = threading.Lock()
_SHARED_MONITOR: Optional[RealtimeScreenMonitor] = None


def get_screen_monitor() -> RealtimeScreenMonitor:
    """Return the shared RealtimeScreenMonitor singleton."""
    global _SHARED_MONITOR
    with _MONITOR_LOCK:
        if _SHARED_MONITOR is None:
            _SHARED_MONITOR = RealtimeScreenMonitor()
        return _SHARED_MONITOR


# ── Observe -> Plan -> Act -> Verify -> Self-Correct Visual Task Operator ────

_BLOCKED_DESTRUCTIVE_HOTKEYS = {
    "alt+f4",
    "ctrl+alt+del",
    "win+l",
}


def _default_vision_step_planner(
    goal: str,
    frame: ScreenFrame,
    history: list[dict],
) -> dict:
    """
    Ask the active vision-capable model (Gemini primary, or OpenAI-compatible vision fallback)
    for the single next GUI action based on the current grid-annotated screen frame and
    previous step verification feedback.
    """
    hist_text = json.dumps(history[-6:], ensure_ascii=False) if history else "[]"
    prompt = (
        f"You are SILENT's real-time desktop GUI operator.\n"
        f"Screen resolution: {frame.width}x{frame.height} pixels (cyan grid labels show exact pixel x,y).\n"
        f"USER GOAL: {goal}\n"
        f"PREVIOUS STEPS & VERIFICATION: {hist_text}\n\n"
        "Inspect the CURRENT screenshot carefully. If a previous click/action did not work "
        "(e.g. low screen change or wrong popup/field), CORRECT IT mid-task by choosing a better "
        "coordinate, scrolling, focusing the right window, or pressing Escape/Backspace.\n"
        "Respond with ONLY a single JSON object (no markdown fences) with keys:\n"
        '  "thought": short observation of what is currently on screen and whether the previous step worked,\n'
        '  "action": one of ["click", "double_click", "right_click", "move", "drag", "scroll", "type", "smart_type", "hotkey", "press", "clear_field", "focus_window", "wait", "done", "abort"],\n'
        '  "params": object with action parameters (e.g. {"x": 500, "y": 300} or {"text": "hello"} or {"keys": "ctrl+s"} or {"key": "enter"} or {"direction": "down", "amount": 4}),\n'
        '  "summary": short final summary if action is "done" or "abort".'
    )

    # 1. Try Gemini Vision first
    try:
        from core import gemini
        from google.genai import types as gtypes
        resp = gemini.call(
            [gtypes.Part.from_bytes(data=frame.jpeg_bytes, mime_type="image/jpeg"), prompt],
            tier=gemini.FAST,
            timeout_ms=25_000,
        )
        if resp is not None and getattr(resp, "text", ""):
            return _parse_planner_json(resp.text)
    except Exception:
        pass

    # 2. Fallback to active multi-provider OpenAI-compatible vision endpoint (OpenAI / Grok / NVIDIA NIM VL)
    try:
        import urllib.request
        from core.api_manager import API_MANAGER
        active = API_MANAGER.get_active_provider()
        if active in ("openai", "grok", "nvidia_nim", "openrouter"):
            key = API_MANAGER.get_api_key(active)
            base_url = API_MANAGER.get_base_url(active).rstrip("/")
            model = API_MANAGER.get_model(active)
            if key and base_url:
                b64 = base64.b64encode(frame.jpeg_bytes).decode("ascii")
                payload = {
                    "model": model,
                    "messages": [{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                        ],
                    }],
                    "max_tokens": 350,
                    "temperature": 0.1,
                }
                req = urllib.request.Request(
                    f"{base_url}/chat/completions",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=25) as r:
                    data = json.loads(r.read().decode("utf-8"))
                txt = data["choices"][0]["message"]["content"]
                return _parse_planner_json(txt)
    except Exception as e:
        return {"action": "abort", "thought": f"Vision planner unavailable: {e}", "params": {}, "summary": str(e)}

    return {
        "action": "abort",
        "thought": "No vision-capable API key is configured.",
        "params": {},
        "summary": "Configure a vision-capable API key (Gemini, OpenAI, Grok, or NVIDIA NIM VL) for autonomous visual tasks.",
    }


def _parse_planner_json(raw_text: str) -> dict:
    text = str(raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {"action": "abort", "thought": f"Unparseable planner response: {text[:160]}", "params": {}, "summary": text[:160]}


class ScreenTaskOperator:
    """
    Executes multi-step desktop GUI tasks using an Observe -> Act -> Verify -> Self-Correct loop.
    Supports live emergency stop and mid-task self-correction when an action fails to land.
    """

    def __init__(
        self,
        monitor: Optional[RealtimeScreenMonitor] = None,
        planner_fn: Optional[Callable[[str, ScreenFrame, list[dict]], dict]] = None,
        executor_fn: Optional[Callable[[dict], str]] = None,
        settle_delay: float = 0.45,
    ):
        self._monitor = monitor or get_screen_monitor()
        self._planner_fn = planner_fn or _default_vision_step_planner
        self._executor_fn = executor_fn
        self._settle_delay = max(0.0, float(settle_delay))
        self._stop_event = threading.Event()

    def emergency_stop(self) -> str:
        self._stop_event.set()
        return "Emergency stop triggered for visual screen task."

    def _run_action(self, action: str, params: dict) -> str:
        if action == "hotkey":
            raw_keys = str(params.get("keys", "")).lower().replace(" ", "")
            if raw_keys in _BLOCKED_DESTRUCTIVE_HOTKEYS and not params.get("confirmed"):
                return f"Blocked high-risk hotkey '{raw_keys}' without explicit confirmation."
        payload = dict(params or {})
        payload["action"] = action
        if self._executor_fn is not None:
            return str(self._executor_fn(payload))
        from actions.computer_control import computer_control
        return str(computer_control(payload))

    def run_task(
        self,
        goal: str,
        max_steps: int = 8,
        on_step: Optional[Callable[[dict], None]] = None,
    ) -> dict:
        """
        Run a closed-loop visual task with mid-task observation & self-correction.
        Returns dict with keys: status ('done'|'stopped'|'max_steps'|'aborted'), summary, steps.
        """
        self._stop_event.clear()
        max_steps = max(1, min(20, int(max_steps)))
        history: list[dict] = []

        for step_idx in range(1, max_steps + 1):
            if self._stop_event.is_set():
                return {
                    "status": "stopped",
                    "summary": f"Stopped by user at step {step_idx}.",
                    "steps": history,
                }

            # 1. OBSERVE current screen with coordinate grid
            before_frame = self._monitor.capture_once(with_grid=True)

            # 2. PLAN next step (or mid-task correction based on prior verification)
            plan = self._planner_fn(goal, before_frame, history) or {}
            action = str(plan.get("action", "abort")).lower().strip()
            params = plan.get("params") if isinstance(plan.get("params"), dict) else {}
            thought = str(plan.get("thought", "")).strip()

            if action == "done":
                entry = {
                    "step": step_idx,
                    "action": "done",
                    "thought": thought,
                    "result": str(plan.get("summary") or "Goal completed."),
                    "verified": True,
                }
                history.append(entry)
                if on_step:
                    on_step(entry)
                return {"status": "done", "summary": entry["result"], "steps": history}

            if action == "abort":
                entry = {
                    "step": step_idx,
                    "action": "abort",
                    "thought": thought,
                    "result": str(plan.get("summary") or thought or "Aborted."),
                    "verified": False,
                }
                history.append(entry)
                if on_step:
                    on_step(entry)
                return {"status": "aborted", "summary": entry["result"], "steps": history}

            # 3. ACT using real mouse / keyboard controls
            result = self._run_action(action, params)

            if self._settle_delay > 0:
                time.sleep(self._settle_delay)

            # 4. VERIFY post-action screen state to detect whether self-correction is needed
            after_frame = self._monitor.capture_once(with_grid=False)
            delta = _compute_frame_diff(before_frame.thumb_gray, after_frame.thumb_gray)
            needs_correction = (action in ("click", "double_click", "right_click", "type", "smart_type", "press", "hotkey")) and (delta < 0.003)

            entry = {
                "step": step_idx,
                "action": action,
                "params": params,
                "thought": thought,
                "result": result,
                "screen_delta": round(delta, 4),
                "verified": not needs_correction,
                "correction_hint": (
                    "Screen barely changed after this action; verify target position/focus and self-correct on next step."
                    if needs_correction else ""
                ),
            }
            history.append(entry)
            if on_step:
                on_step(entry)

        return {
            "status": "max_steps",
            "summary": f"Reached max_steps ({max_steps}) without final completion signal.",
            "steps": history,
        }


_OPERATOR_LOCK = threading.Lock()
_SHARED_OPERATOR: Optional[ScreenTaskOperator] = None


def get_screen_task_operator() -> ScreenTaskOperator:
    global _SHARED_OPERATOR
    with _OPERATOR_LOCK:
        if _SHARED_OPERATOR is None:
            _SHARED_OPERATOR = ScreenTaskOperator(monitor=get_screen_monitor())
        return _SHARED_OPERATOR

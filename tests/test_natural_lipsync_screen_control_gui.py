"""Automated verification for natural teeth lip-sync, real-time screen monitoring,
mid-task visual self-correction, and zero-overlap GUI button alignment."""
from __future__ import annotations

import re
import time
import unittest
from pathlib import Path

import numpy as np
import PIL.Image
import PIL.ImageDraw

from core.avatar_face_engine import FemaleAvatarController
from core.screen_monitor import (
    RealtimeScreenMonitor,
    ScreenTaskOperator,
    annotate_coordinate_grid,
)
from actions.computer_control import computer_control


class TestNaturalLipsyncTeeth(unittest.TestCase):
    def test_closed_vs_open_teeth_and_cavity_realism(self):
        ctrl = FemaleAvatarController()
        ctrl.mouth_openness = 0.0
        ctrl.mouth_width = 0.0
        ctrl.blink_amount = 0.0
        closed = ctrl.render_rgba(step=False, glow_phase=0.5)

        ctrl.mouth_openness = 0.65
        ctrl.mouth_width = 0.25
        opened = ctrl.render_rgba(step=False, glow_phase=0.5)

        # Mouth aperture region on full avatar canvas: fx1=160, fy1=115 -> mcx=292, mcy=292
        mouth_closed = closed[285:308, 276:308, :3].astype(np.float32)
        mouth_opened = opened[285:308, 276:308, :3].astype(np.float32)

        # Mouth visibly articulates between closed and open
        mean_diff = float(np.mean(np.abs(mouth_opened - mouth_closed)))
        self.assertGreater(mean_diff, 14.0, f"Mouth articulation diff too small: {mean_diff:.2f}")

        # Upper teeth row sits inside top of opening with natural pearlescent brightness
        teeth_band = opened[286:292, 284:300, :3].astype(np.float32)
        self.assertGreater(float(np.max(teeth_band)), 190.0, "Upper teeth pearlescent visibility too dim")

        # Deep oral cavity sits directly beneath upper teeth
        cavity_core = opened[293:299, 286:298, :3].astype(np.float32)
        self.assertLess(float(np.min(cavity_core)), 55.0, "Dark oral cavity depth missing")

        # Outside face patch remains completely untouched
        self.assertTrue(np.array_equal(closed[:80, :80], opened[:80, :80]))


class TestRealtimeScreenMonitorAndSelfCorrection(unittest.TestCase):
    def test_monitor_detects_screen_changes_and_fires_callbacks(self):
        state = {"color": (20, 30, 40)}

        def fake_capture():
            return PIL.Image.new("RGB", (640, 360), state["color"])

        mon = RealtimeScreenMonitor(fps=5.0, change_threshold=0.01, capture_fn=fake_capture)
        received = []
        mon.register_callback(lambda f: received.append(f.seq_id))

        msg = mon.start()
        self.assertIn("started", msg.lower())
        self.assertTrue(mon.is_running)

        time.sleep(0.35)
        initial_callbacks = len(received)
        self.assertGreaterEqual(initial_callbacks, 1)

        # Change screen content -> should trigger change_ratio > 0.1 and callback
        state["color"] = (210, 220, 235)
        time.sleep(0.35)
        latest = mon.get_latest_frame()
        self.assertIsNotNone(latest)
        self.assertGreater(len(received), initial_callbacks)
        self.assertEqual((latest.width, latest.height), (640, 360))

        stop_msg = mon.stop()
        self.assertIn("stopped", stop_msg.lower())
        self.assertFalse(mon.is_running)

    def test_coordinate_grid_overlay(self):
        img = PIL.Image.new("RGB", (800, 450), (15, 20, 30))
        gridded = annotate_coordinate_grid(img)
        self.assertEqual(gridded.size, (800, 450))
        self.assertGreater(float(np.mean(np.abs(np.asarray(gridded, dtype=np.float32) - np.asarray(img, dtype=np.float32)))), 0.5)

    def test_visual_task_mid_task_self_correction(self):
        screen_state = {"clicked_correct": False}

        def fake_capture():
            color = (40, 180, 90) if screen_state["clicked_correct"] else (20, 25, 35)
            return PIL.Image.new("RGB", (800, 600), color)

        mon = RealtimeScreenMonitor(capture_fn=fake_capture)
        actions_taken = []

        def fake_executor(payload: dict) -> str:
            actions_taken.append(payload)
            if payload.get("action") == "click" and payload.get("x") == 400 and payload.get("y") == 300:
                screen_state["clicked_correct"] = True
                return "Clicked (400, 300)"
            return f"Clicked ({payload.get('x')}, {payload.get('y')})"

        def fake_planner(goal: str, frame, history: list[dict]) -> dict:
            if not history:
                # Step 1: initial click misses the button
                return {"action": "click", "params": {"x": 100, "y": 100}, "thought": "Clicking initial spot"}
            if len(history) == 1:
                # Verify Step 1 was flagged for mid-task self-correction!
                self.assertFalse(history[0]["verified"])
                self.assertIn("self-correct", history[0]["correction_hint"].lower())
                return {"action": "click", "params": {"x": 400, "y": 300}, "thought": "Self-correcting to true button"}
            # Step 2 succeeded (screen changed) -> finish
            self.assertTrue(history[1]["verified"])
            return {"action": "done", "params": {}, "thought": "Button activated", "summary": "Clicked target after self-correction."}

        op = ScreenTaskOperator(monitor=mon, planner_fn=fake_planner, executor_fn=fake_executor, settle_delay=0.0)
        res = op.run_task("Click the Submit button", max_steps=5)
        self.assertEqual(res["status"], "done")
        self.assertEqual(len(res["steps"]), 3)
        self.assertTrue(screen_state["clicked_correct"])

    def test_destructive_hotkey_blocked_and_computer_control_dispatch(self):
        op = ScreenTaskOperator(
            monitor=RealtimeScreenMonitor(capture_fn=lambda: PIL.Image.new("RGB", (320, 180), (0, 0, 0))),
            settle_delay=0.0,
        )
        blocked = op._run_action("hotkey", {"keys": "alt+f4"})
        self.assertIn("Blocked", blocked)

        status = computer_control({"action": "screen_monitor_status"})
        self.assertIn("Real-time screen monitor:", status)
        stop = computer_control({"action": "emergency_stop"})
        self.assertIn("Emergency stop", stop)


class TestGuiButtonAlignmentZeroOverlap(unittest.TestCase):
    def test_all_holographic_controls_non_overlapping_and_aligned(self):
        ui_src = Path("ui.py").read_text(encoding="utf-8")
        # Extract _set_norm calls inside _layout_holographic_controls
        m = re.search(r"def _layout_holographic_controls\(self\):(.*?)def _on_toggle_screen_monitor", ui_src, flags=re.DOTALL)
        self.assertIsNotNone(m, "_layout_holographic_controls block not found")
        block = m.group(1)

        # Parse literal numeric _set_norm(self.<name>, nx, ny, nw, nh)
        rects = {}
        for match in re.finditer(
            r"_set_norm\(self\.([a-zA-Z0-9_]+),\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+)\)",
            block,
        ):
            name = match.group(1)
            rects[name] = tuple(float(match.group(i)) for i in range(2, 6))

        # Must include our fixed controls + new screen_monitor_btn
        for req in ("nav_memory_btn", "nav_tools_btn", "nav_about_btn", "voice_combo", "volume_slider", "screen_monitor_btn", "api_btn", "settings_btn"):
            self.assertIn(req, rects, f"Missing control {req} in _layout_holographic_controls")

        # Check all bounds in [0, 1] and zero pairwise overlap
        names = list(rects.keys())
        for i in range(len(names)):
            x1, y1, w1, h1 = rects[names[i]]
            self.assertGreaterEqual(x1, 0.0)
            self.assertGreaterEqual(y1, 0.0)
            self.assertLessEqual(x1 + w1, 1.0)
            self.assertLessEqual(y1 + h1, 1.0)
            for j in range(i + 1, len(names)):
                x2, y2, w2, h2 = rects[names[j]]
                overlaps = (x1 < x2 + w2 and x1 + w1 > x2 and y1 < y2 + h2 and y1 + h1 > y2)
                self.assertFalse(overlaps, f"Overlap detected between {names[i]} and {names[j]}")




class TestAnimatedSilentV2Logo(unittest.TestCase):
    def test_logo_animates_across_phases(self):
        from core.offscreen_renderer import HolographicSceneCompositor
        comp = HolographicSceneCompositor()
        f1 = np.array(comp.render_frame(override_state={"phase": 0.4, "rotation": 10.0, "mouth_openness": 0.5}))
        f2 = np.array(comp.render_frame(override_state={"phase": 1.3, "rotation": 40.0, "mouth_openness": 0.5}))
        logo1 = f1[92:196, 102:536].astype(np.float32)
        logo2 = f2[92:196, 102:536].astype(np.float32)
        diff = float(np.mean(np.abs(logo2 - logo1)))
        comp.avatar_engine.interrupt()
        self.assertGreater(diff, 2.0, f"SILENT V2 logo animation diff too small: {diff:.2f}")


if __name__ == "__main__":
    unittest.main()

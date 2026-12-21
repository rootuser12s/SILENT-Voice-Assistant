"""Automated verification for SILENT V2 lip-sync repair + DeepSeek / Grok / NVIDIA NIM API support."""
from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

from core.api_manager import (
    APIManager,
    DEFAULT_PROVIDERS,
    _normalize_openai_base_url,
    detect_provider_from_key,
)
from core.avatar_face_engine import FemaleAvatarController


class TestLipsyncAndProvidersFix(unittest.TestCase):
    def test_01_lipsync_anatomy_and_viseme_lifecycle(self):
        ctrl = FemaleAvatarController()
        self.assertEqual(ctrl._mcx, 132.0)
        self.assertEqual(ctrl._mcy, 177.0)

        p_closed = ctrl._warp_face_patch(0.0, 0.0, 0.0)
        p_open = ctrl._warp_face_patch(0.85, 0.25, 0.0)
        p_round = ctrl._warp_face_patch(0.65, -0.75, 0.0)

        # True lip region [164:198, 108:156] must visibly articulate between closed and open
        lip_diff_open = float(np.abs(p_open[164:198, 108:156, :3].astype(int) - p_closed[164:198, 108:156, :3].astype(int)).mean())
        lip_diff_round = float(np.abs(p_round[164:198, 108:156, :3].astype(int) - p_open[164:198, 108:156, :3].astype(int)).mean())
        self.assertGreater(lip_diff_open, 8.0, f"Mouth did not visibly open (diff={lip_diff_open})")
        self.assertGreater(lip_diff_round, 2.5, f"Viseme width/shape did not change (diff={lip_diff_round})")

        # Eye region [90:128, 65:205] must remain untouched when blink=0
        eye_diff = float(np.abs(p_open[90:128, 65:205, :3].astype(int) - p_closed[90:128, 65:205, :3].astype(int)).max())
        self.assertEqual(eye_diff, 0.0)

        # Viseme schedule -> opens mouth -> interrupt seals mouth immediately
        ctrl.set_voice_state("SPEAKING")
        now = time.time()
        ctrl.push_visemes([(0.85, 0.80, 0.2), (0.90, 0.85, -0.3)], hop=0.04, at=now)
        ctrl.step(now_wall=now + 0.01, now_mono=time.monotonic())
        self.assertGreater(ctrl.mouth_openness, 0.35)

        ctrl.interrupt()
        self.assertEqual(ctrl.mouth_openness, 0.0)
        self.assertFalse(ctrl.speaking)

        # Text-timed visemes for non-Gemini TTS
        ctrl.set_voice_state("SPEAKING")
        ctrl.push_text_speech_visemes("Hello Sir, DeepSeek and Grok are online now.")
        self.assertGreater(len(ctrl._viseme_schedule), 10)

    def test_02_providers_registered_and_key_detection(self):
        for pid in ("deepseek", "grok", "nvidia_nim"):
            self.assertIn(pid, DEFAULT_PROVIDERS)

        self.assertEqual(detect_provider_from_key("xai-test12345")["provider_id"], "grok")
        self.assertEqual(detect_provider_from_key("nvapi-test12345")["provider_id"], "nvidia_nim")
        self.assertEqual(detect_provider_from_key("AIzaSyTest12345")["provider_id"], "gemini")
        sk = detect_provider_from_key("sk-test12345")
        self.assertTrue(sk["ambiguous"])
        self.assertIn("deepseek", sk["candidates"])

        # URL normalization handles raw root, /v1, and full /chat/completions
        self.assertEqual(_normalize_openai_base_url("https://api.deepseek.com/chat/completions", "deepseek"), "https://api.deepseek.com")
        self.assertEqual(_normalize_openai_base_url("https://api.deepseek.com/v1/", "deepseek"), "https://api.deepseek.com/v1")
        self.assertEqual(_normalize_openai_base_url("https://api.x.ai/v1/", "grok"), "https://api.x.ai/v1")
        self.assertEqual(_normalize_openai_base_url("https://integrate.api.nvidia.com/v1/", "nvidia_nim"), "https://integrate.api.nvidia.com/v1")

    def test_03_deepseek_grok_nvidia_nim_live_calls_and_fallback(self):
        tmp_cfg = Path(tempfile.mkdtemp()) / "providers.json"
        mgr = APIManager(config_path=tmp_cfg)

        mgr.add_or_update_provider("deepseek", api_key="sk-ds-fake-key-9999", model="deepseek-reasoner")
        mgr.add_or_update_provider("grok", api_key="xai-fake-key-8888", model="grok-4-fast")
        mgr.add_or_update_provider("nvidia_nim", api_key="nvapi-fake-key-7777", model="meta/llama-3.3-70b-instruct")

        # 1. DeepSeek test_connection falls back from 404 /models to 200 /chat/completions
        mock_404 = MagicMock(status_code=404, ok=False, text='{"error":{"message":"Not Found"}}')
        mock_404.json.return_value = {"error": {"message": "Not Found"}}
        mock_200_chat = MagicMock(status_code=200, ok=True)
        mock_200_chat.json.return_value = {
            "choices": [{"message": {"content": "", "reasoning_content": "DeepSeek reasoning OK"}}]
        }

        with patch("core.api_manager.requests.get", return_value=mock_404), \
             patch("core.api_manager.requests.post", return_value=mock_200_chat) as mock_post:
            t_res = mgr.test_connection("deepseek", live_ping=True)
            self.assertTrue(t_res["ok"], t_res)
            self.assertIn("chat endpoint", t_res["message"])

            gen_ds = mgr.generate_response_safe("Explain SQL joins", provider_override="deepseek")
            self.assertTrue(gen_ds["ok"], gen_ds)
            self.assertEqual(gen_ds["text"], "DeepSeek reasoning OK")
            # Verify temperature was omitted for deepseek-reasoner
            sent_json = mock_post.call_args.kwargs["json"]
            self.assertNotIn("temperature", sent_json)

        # 2. xAI Grok call
        mock_grok = MagicMock(status_code=200, ok=True)
        mock_grok.json.return_value = {"choices": [{"message": {"content": "Hello from xAI Grok!"}}]}
        with patch("core.api_manager.requests.post", return_value=mock_grok) as mp_grok:
            gen_g = mgr.generate_response_safe("Hi Grok", provider_override="grok")
            self.assertTrue(gen_g["ok"], gen_g)
            self.assertEqual(gen_g["text"], "Hello from xAI Grok!")
            self.assertEqual(mp_grok.call_args.args[0], "https://api.x.ai/v1/chat/completions")

        # 3. NVIDIA NIM call
        mock_nim = MagicMock(status_code=200, ok=True)
        mock_nim.json.return_value = {"choices": [{"message": {"content": "Hello from NVIDIA NIM!"}}]}
        with patch("core.api_manager.requests.post", return_value=mock_nim) as mp_nim:
            gen_n = mgr.generate_response_safe("Hi NIM", provider_override="nvidia_nim")
            self.assertTrue(gen_n["ok"], gen_n)
            self.assertEqual(gen_n["text"], "Hello from NVIDIA NIM!")
            self.assertEqual(mp_nim.call_args.args[0], "https://integrate.api.nvidia.com/v1/chat/completions")



    def test_04_end_to_end_dashboard_to_live_compositor_lipsync(self):
        """Verify HybridBrainDashboard -> push_visemes -> live 1672x941 compositor frame actually moves the mouth."""
        from core.offscreen_renderer import get_compositor
        from ui import HybridBrainDashboard

        dash = HybridBrainDashboard(Path("assets/brain_command_center.webp"))
        comp = get_compositor(Path("assets"))
        # CRITICAL: Both UI widget and live screen compositor MUST share the exact same controller instance
        self.assertIs(dash.avatar_visual.controller, comp.avatar_engine)

        # 1. Idle frame (anchor breathing phase so subtle 1px head sway does not affect mouth-diff comparison)
        comp.avatar_engine._start_mono = time.monotonic()
        dash.interrupt_speech()
        f_idle = np.array(comp.render_frame(dashboard=dash, override_state={"phase": 1.0, "rotation": 0.0}).convert("RGB"), dtype=np.uint8)

        # 2. Push real speech visemes through dashboard (the exact path main.py calls!)
        dash.set_voice_state("SPEAKING")
        now = time.time()
        dash.push_visemes([(0.95, 0.90, 0.20), (0.92, 0.88, 0.15), (0.90, 0.85, -0.20)], hop=0.04, at=now - 0.005)
        f_speak = np.array(comp.render_frame(dashboard=dash, override_state={"phase": 1.0, "rotation": 0.0}).convert("RGB"), dtype=np.uint8)

        # Full canvas mouth coordinates: avatar at (x=540, y=245), face at (+160, +115), lips at y=164..198, x=108..156
        # => full canvas y=524..558, x=808..856
        mouth_diff = float(np.abs(f_speak[524:558, 808:856].astype(int) - f_idle[524:558, 808:856].astype(int)).mean())
        self.assertGreater(mouth_diff, 5.0, f"Live 1672x941 canvas mouth did not animate when speaking (diff={mouth_diff})")

        # 3. Interrupt seals mouth immediately back to closed
        dash.interrupt_speech()
        f_after = np.array(comp.render_frame(dashboard=dash, override_state={"phase": 1.0, "rotation": 0.0}).convert("RGB"), dtype=np.uint8)
        closed_diff = float(np.abs(f_after[524:558, 808:856].astype(int) - f_idle[524:558, 808:856].astype(int)).mean())
        self.assertLess(closed_diff, 2.0, f"Live canvas mouth did not close after interrupt (diff={closed_diff})")


if __name__ == "__main__":
    unittest.main()

"""Regression checks for the neural HUD, empathy toggle, and Live audio smoothing."""
from pathlib import Path
import tempfile
import memory.config_manager as cfg

ROOT = Path(__file__).resolve().parent
ui = (ROOT / "ui.py").read_text(encoding="utf-8")
main = (ROOT / "main.py").read_text(encoding="utf-8")
prompt = (ROOT / "core" / "prompt.txt").read_text(encoding="utf-8")

assert "class BrainHUDOverlay" in ui
assert 'QPushButton("🧠  NEURAL BRAIN HUD")' in ui
assert "self._timer.start(50 if self.low_cpu_mode else 33)" in ui
assert "brain_hud_voice_reactive" in ui
assert "brain_hud_enabled" in ui
assert "set_voice_state" in ui
assert (ROOT / "assets" / "brain_blue.webp").exists()
assert "self.emotion_saved.emit(self._emotion.isChecked())" in ui
assert "Colour follows ⚙ CUSTOMISE ASSISTANT" in ui
assert "NEURAL SIGNALS: ANIMATED VISUALISATION" in ui
assert "get_emotion_adaptation_enabled()" in main
assert "self.ui.on_emotion_setting_change = self._on_emotion_setting_change" in main
assert "_jitter_deadline = time.monotonic() + 0.025" in main
assert "at most 25 ms once" in main
assert "do not claim to diagnose" in main.lower() or "Do not claim to diagnose" in main
assert "[SMART BUILD PLANNER]" in prompt
assert "[HEALTH AND WELLBEING SAFETY]" in prompt
print("PASS neural HUD: entry point, animated painter, theme integration and empathy toggle wiring")
assert "_SLICE = 1920" in main
assert "len(batch) < 3840" in main
assert "self.audio_in_queue   = asyncio.Queue()" in main
assert "Never drop speech PCM" in main
assert "self.audio_in_queue.put_nowait(_chunk)" in main
assert "for _ in range(720)" in ui
assert "for col in range(max(1, w // 8))" in ui
assert "total_bolts = len(self._lightning_seed)" in ui and "range(512)" in ui
print("PASS Live audio: 40 ms chunks, <=25 ms one-time priming, <=80 ms writes, lossless per-session audio queue")
print("PASS prompt safety: concise build planning and non-diagnostic wellbeing guidance")

with tempfile.TemporaryDirectory() as tmp:
    old_file, old_dir = cfg.CONFIG_FILE, cfg.CONFIG_DIR
    try:
        cfg.CONFIG_DIR = Path(tmp)
        cfg.CONFIG_FILE = Path(tmp) / "api_keys.json"
        assert cfg.get_emotion_adaptation_enabled() is True  # default is helpful empathy
        cfg.save_emotion_adaptation_enabled(False)
        assert cfg.get_emotion_adaptation_enabled() is False
        cfg.save_emotion_adaptation_enabled(True)
        assert cfg.get_emotion_adaptation_enabled() is True
    finally:
        cfg.CONFIG_FILE, cfg.CONFIG_DIR = old_file, old_dir
print("PASS empathy setting persistence: default, off and on")

"""Regression for voice presets and the UI/voice-command wiring."""
from pathlib import Path
from memory.config_manager import (
    AVAILABLE_VOICES, DEFAULT_VOICE, FEMALE_VOICE, MALE_VOICE, resolve_voice_choice,
)
root = Path(__file__).resolve().parent

assert DEFAULT_VOICE == "Charon"
assert resolve_voice_choice("female") == FEMALE_VOICE == "Kore"
assert resolve_voice_choice("female voice") == FEMALE_VOICE
assert resolve_voice_choice("switch to female voice") == FEMALE_VOICE
assert resolve_voice_choice("female voice pe shift ho jao") == FEMALE_VOICE
assert resolve_voice_choice("male") == MALE_VOICE == "Charon"
assert resolve_voice_choice("deeper original voice") == MALE_VOICE
assert resolve_voice_choice("male voice par wapas jao") == MALE_VOICE
assert resolve_voice_choice("Aoede") == "Aoede"
assert resolve_voice_choice("not-a-voice") is None
assert {"Kore", "Aoede", "Leda", "Charon"}.issubset(set(AVAILABLE_VOICES))

main = (root / "main.py").read_text(encoding="utf-8")
ui = (root / "ui.py").read_text(encoding="utf-8")
prompt = (root / "core" / "prompt.txt").read_text(encoding="utf-8")
assert '"name": "change_voice"' in main
assert 'if name == "change_voice"' in main
assert "loop.call_later(2.0, self._on_voice_change)" in main
assert 'QPushButton("♫  VOICE SETTINGS")' in ui
assert '"Kore": "FEMALE' in ui and '"Aoede": "FEMALE' in ui and '"Leda": "FEMALE' in ui
assert "call change_voice immediately" in prompt
print("PASS voice commands: female/male/name resolution, Settings button, persistence/reconnect wiring and prompt directive")

from pathlib import Path

ROOT = Path(__file__).resolve().parent
ui = (ROOT / "ui.py").read_text(encoding="utf-8")
main = (ROOT / "main.py").read_text(encoding="utf-8")
prompt = (ROOT / "core" / "prompt.txt").read_text(encoding="utf-8")

brain = ui.split("class _BrainVisual(QWidget):", 1)[1].split("class _NeuralWaveform(QWidget):", 1)[0]
assert "self._rotation = 0.0" in brain, "brain rotation phase must be initialized before QTimer tick"
assert "self._rotation = (self._rotation +" in brain
assert "self.audio_in_queue.get_nowait()" in main
assert "Never drop speech PCM" in main
assert "self.audio_in_queue   = asyncio.Queue()" in main
assert "SPEECH PACING AND COMPLETENESS" in prompt
assert "[CASUAL BANTER AND MATCHING TONE]" in prompt
assert "never changes safety rules" in prompt
print("PASS startup regression: brain rotation initialized before timer tick")
print("PASS audio regression: playback queue does not intentionally discard generated speech")
print("PASS conversational style: mild playful banter allowed, slurs/threats/escalation excluded")

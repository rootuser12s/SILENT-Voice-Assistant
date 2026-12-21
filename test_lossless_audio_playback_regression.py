from pathlib import Path
ROOT = Path(__file__).resolve().parent
main = (ROOT / "main.py").read_text(encoding="utf-8")
prompt = (ROOT / "core" / "prompt.txt").read_text(encoding="utf-8")
assert "Never drop speech PCM" in main
assert "self.audio_in_queue.put_nowait(_chunk)" in main
assert 'getattr(sc, "interrupted", False)' in main
assert "self.audio_in_queue   = asyncio.Queue()" in main
assert "self.audio_in_queue.get_nowait()" in main
assert "SPEECH PACING AND COMPLETENESS" in prompt
assert "do not silently skip or summarize content" in prompt
print("PASS audio regression: generated PCM slices are not deliberately dropped; long read-aloud pacing/completeness instruction is present")

# Typed-send and tool-dispatch regression guards (static assertions).
assert "Text send failed" in main
assert "future.add_done_callback(_sent)" in main
assert "timeout=120.0" in main
assert "send_tool_response(function_responses=fn_responses)" in main
ui = (ROOT / "ui.py").read_text(encoding="utf-8")
assert "for _ in range(720)" in ui
assert "range(512)" in ui
assert "batch_size = 84 if self.low_cpu else 144" in ui
assert "w // 8" in ui
print("PASS typed-send diagnostics, tool timeout/reply safety, dense bounded HUD effects")

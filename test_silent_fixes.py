"""Regression tests for network messaging, Excel cell filling, and policy gates."""
from pathlib import Path
import socket
import tempfile
from openpyxl import Workbook, load_workbook
from core.network_diagnostics import explain_connection_error, _order_by_reachable_family
from actions.file_processor import _fill_excel_cells, _process_data
from core.silent_bridge import _risk_for
from silent_v2_all_in_one import RiskLevel

assert "VPN is not automatically required" in explain_connection_error("TimeoutError: timed out")
assert "DNS lookup failed" in explain_connection_error("getaddrinfo failed")
assert "API key" in explain_connection_error("API key not valid")
assert "quota" in explain_connection_error("429 resource_exhausted quota")
print("PASS network diagnostics: timeout/DNS/key/quota errors give targeted advice")

# Adaptive routing must support either family, without hardcoding IPv4.
_fake_records = [
    (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2001:4860::1", 443, 0, 0)),
    (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("172.217.113.4", 443)),
]
assert [r[0] for r in _order_by_reachable_family(_fake_records, {socket.AF_INET})] == [socket.AF_INET]
assert [r[0] for r in _order_by_reachable_family(_fake_records, {socket.AF_INET6})] == [socket.AF_INET6]
assert _order_by_reachable_family(_fake_records, {socket.AF_INET, socket.AF_INET6}) == _fake_records
assert _order_by_reachable_family(_fake_records, set()) == _fake_records
print("PASS network routing: IPv4-only, IPv6-only, dual-stack, and undecidable cases")

# Gemini Live audio must declare its 16 kHz PCM sample rate.
main_source = Path(__file__).with_name("main.py").read_text(encoding="utf-8")
server_source = Path(__file__).with_name("dashboard").joinpath("server.py").read_text(encoding="utf-8")
assert '"mime_type": "audio/pcm;rate=16000"' in main_source
assert '"mime_type": "audio/pcm;rate=16000"' in server_source
print("PASS audio input: desktop and phone mic PCM declare 16 kHz sample rate")

from memory.config_manager import AVAILABLE_VOICES, DEFAULT_VOICE
assert {"Kore", "Aoede", "Leda", "Zephyr", "Charon", "Puck", "Fenrir"}.issubset(set(AVAILABLE_VOICES))
assert DEFAULT_VOICE == "Charon"
from core.audio_streaming import pcm16_mono_to_target
import numpy as np
sample16 = np.array([0, 1000, -1000, 32767, -32768], dtype=np.int16)
assert pcm16_mono_to_target(sample16, 16000) == sample16.astype("<i2", copy=False).tobytes()
sample48 = np.tile(np.array([0, 1000, -1000], dtype=np.int16), 160)
converted = pcm16_mono_to_target(sample48, 48000)
assert len(converted) == 160 * 2, len(converted)
assert len(pcm16_mono_to_target(np.zeros((441, 1), dtype=np.int16), 44100)) == 160 * 2
print("PASS audio conversion: 16 kHz passthrough and 44.1/48 kHz resampling")
print("PASS voice settings: original deeper voice plus feminine and alternate options")
import memory.config_manager as _cfg
with tempfile.TemporaryDirectory() as tmp:
    _old_config_file, _old_config_dir = _cfg.CONFIG_FILE, _cfg.CONFIG_DIR
    try:
        _cfg.CONFIG_DIR = Path(tmp)
        _cfg.CONFIG_FILE = Path(tmp) / "api_keys.json"
        _cfg.save_voice("Leda")
        assert _cfg.get_voice() == "Leda"
        _cfg.save_voice("Charon")
        assert _cfg.get_voice() == "Charon"
    finally:
        _cfg.CONFIG_FILE, _cfg.CONFIG_DIR = _old_config_file, _old_config_dir
print("PASS voice persistence: user can switch and save female/deeper voice choices")

with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / "book.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws["A1"] = "Name"
    ws["A2"] = "Before"
    wb.save(src)
    wb.close()

    result = _fill_excel_cells(src, {"updates": {"Sheet1": {"A2": "Salman", "B2": 42}}})
    assert "Updated 2 cell(s)" in result, result
    assert "Verified saved workbook" in result, result
    out = Path(tmp) / "book_filled.xlsx"
    assert out.exists()
    check = load_workbook(out, data_only=False)
    assert check["Sheet1"]["A2"].value == "Salman"
    assert check["Sheet1"]["B2"].value == 42
    check.close()
    original = load_workbook(src, data_only=False)
    assert original["Sheet1"]["A2"].value == "Before"
    original.close()

    bad = _fill_excel_cells(src, {"updates": {"SheetDoesNotExist": {"A1": "x"}}})
    assert "not found" in bad.lower(), bad
    json_result = _fill_excel_cells(src, {"updates": '{"A3": "from-json"}'})
    assert "Updated 1 cell(s)" in json_result, json_result
    check = load_workbook(Path(tmp) / "book_filled.xlsx", data_only=False)
    assert check["Sheet1"]["A3"].value == "from-json"
    check.close()
print("PASS Excel fill: JSON cell mappings save to a verified copy and preserve the original")

assert _risk_for("file_controller", {"action": "delete"}) == RiskLevel.HIGH
assert _risk_for("send_message", {"receiver": "friend", "message_text": "hi", "platform": "WhatsApp"}) == RiskLevel.LOW
assert _risk_for("send_message", {}) == RiskLevel.HIGH
assert _risk_for("send_message", {"receiver": "a, b", "message_text": "hi", "platform": "WhatsApp"}) == RiskLevel.HIGH
assert _risk_for("send_email", {"to": "a@example.com", "subject": "Hi", "body": "Hello"}) == RiskLevel.LOW
assert _risk_for("send_email", {"to": "a@example.com, b@example.com", "subject": "Hi", "body": "Hello"}) == RiskLevel.HIGH
assert _risk_for("github_tools", {"action": "push"}) == RiskLevel.HIGH
assert _risk_for("github_tools", {"action": "create_pr", "title": "t", "body": "b", "head": "feature"}) == RiskLevel.HIGH
assert _risk_for("computer_settings", {"action": "restart"}) == RiskLevel.HIGH
assert _risk_for("computer_settings", {"action": "volume_up"}) == RiskLevel.LOW
assert _risk_for("file_controller", {"action": "list"}) == RiskLevel.LOW
print("PASS permissions: risky actions gated; routine local actions remain automatic")
from actions.ai_studio import TARGETS, TOOL as AI_STUDIO_TOOL
assert TARGETS["gemini"] == "https://gemini.google.com/app"
assert TARGETS["chatgpt"] == "https://chatgpt.com/"
assert AI_STUDIO_TOOL["name"] == "open_ai_studio"
print("PASS AI hand-off: official allow-listed targets are registered")

with tempfile.TemporaryDirectory() as tmp:
    csv_path = Path(tmp) / "sample.csv"
    csv_path.write_bytes(b"name,score\nA,10\nB,20\n")
    result = _process_data(csv_path, "csv", "info", {})
    assert "Rows: 2" in result, result
print("PASS CSV analysis: supported encoding_errors argument works")

from core.safe_edit import safe_write_text
with tempfile.TemporaryDirectory() as tmp:
    target = Path(tmp) / "sample.py"
    target.write_text("old = True\n", encoding="utf-8")
    result = safe_write_text(target, "new = True\n")
    assert result["backup"] and Path(result["backup"]).read_text(encoding="utf-8") == "old = True\n"
    assert target.read_text(encoding="utf-8") == "new = True\n"
print("PASS safe code editing: existing file backed up and replacement written atomically")

from core import speaker_profiles
with tempfile.TemporaryDirectory() as tmp:
    old_profile = speaker_profiles.PROFILE_FILE
    speaker_profiles.PROFILE_FILE = Path(tmp) / "speakers.json"
    try:
        assert "consent is required" in speaker_profiles.enroll("Test", [1.0] * 16, consent=False)
        assert "saved" in speaker_profiles.enroll("Test", [1.0] * 16, consent=True, voice="female")
        assert speaker_profiles.match([1.0] * 16)["name"] == "Test"
        assert speaker_profiles.remove("Test")
    finally:
        speaker_profiles.PROFILE_FILE = old_profile
print("PASS speaker profiles: consent gate, explicit voice preference, match and removal")

from actions import excel_live, email_sender, github_tools, image_studio, app_typing, speaker_manager, camera_check, emotion_cues
names = {excel_live.TOOL["name"], email_sender.TOOL["name"], github_tools.TOOL["name"], image_studio.TOOL["name"], app_typing.TOOL["name"], speaker_manager.TOOL["name"], camera_check.TOOL["name"], emotion_cues.TOOL["name"]}
for required_name in ("excel_live", "send_email", "github_tools", "generate_image", "type_text", "speaker_manager", "camera_check"):
    assert required_name in names, (required_name, names)
print("PASS action modules: Excel, email, GitHub, image, typing, speaker, camera and emotion modules import")

from core.emotion_cues import infer_text_cues
assert infer_text_cues("I am frustrated")["cue"] == "frustration"
assert infer_text_cues("hello")["cue"] == "uncertain"
print("PASS emotion cues: uncertain text cues never claim certainty")

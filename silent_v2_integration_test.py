"""Quick integration smoke test; does not launch audio/UI or call external APIs."""
from pathlib import Path
import hashlib
import tempfile
from core.silent_bridge import _risk_for, execute_action
from silent_v2_all_in_one import RiskLevel

assert _risk_for("web_search", {"query": "test"}) == RiskLevel.LOW
assert _risk_for("file_controller", {"action": "delete"}) == RiskLevel.HIGH
assert _risk_for("send_message", {}) == RiskLevel.HIGH
assert _risk_for("computer_settings", {"action": "restart"}) == RiskLevel.HIGH
assert _risk_for("terminal", {"command": "shutdown /r /t 0"}) == RiskLevel.HIGH
called = {"yes": False}
def safe_handler(parameters):
    called["yes"] = True
    return "Verified test result"
result = execute_action("web_search", safe_handler, {"query": "test"}, {})
assert called["yes"] and result == "Verified test result", result
print("PASS integration: routine action executes without approval prompt")
assert _risk_for("computer_settings", {"action": "volume_up"}) == RiskLevel.LOW
assert _risk_for("file_controller", {"action": "list"}) == RiskLevel.LOW
assert _risk_for("send_message", {"receiver": "friend", "message_text": "hi", "platform": "WhatsApp"}) == RiskLevel.LOW
assert _risk_for("send_message", {}) == RiskLevel.HIGH
assert _risk_for("send_email", {"to": "a@example.com", "subject": "Hi", "body": "Hello"}) == RiskLevel.LOW
assert _risk_for("terminal", {"command": "pip install pandas"}) == RiskLevel.LOW
assert _risk_for("github_tools", {"action": "push"}) == RiskLevel.HIGH
print("PASS integration: explicit single-recipient message/email and coding installs run directly; destructive/publish actions remain gated")

from actions.terminal import requires_confirmation
assert not requires_confirmation("python main.py")
assert not requires_confirmation("pip install requests")
assert not requires_confirmation("Get-Process")
assert requires_confirmation("shutdown /r /t 0")
assert requires_confirmation("Restart-Computer")
assert requires_confirmation("systemreset.exe")
assert requires_confirmation("Remove-Item -Recurse C:\\temp")
print("PASS integration: terminal runs routine commands directly and gates power/destructive commands")
print("PASS integration: SILENT V2 policy/task adapter imports successfully")

root = Path(__file__).resolve().parent
main_source = (root / "main.py").read_text(encoding="utf-8")
prompt_source = (root / "core" / "prompt.txt").read_text(encoding="utf-8")
assert 'SILENT V2 Professional Version' in main_source
assert 'created by Salman Sir' in main_source
assert 'root_use.r' in main_source
assert 'SILENT V2 Professional Version' in prompt_source
assert 'created by Salman Sir' in prompt_source
assert 'root_use.r' in prompt_source
assert '"SILENT"' in (root / "memory" / "config_manager.py").read_text(encoding="utf-8")
print("PASS integration: SILENT V2 Professional identity, Salman developer attribution, and opt-in Instagram profile configured")

# Startup/audio regression contracts: no surprise news, lossless playback queue,
# correct visible online identity, and no legacy wake phrase in active code.
config_source = (root / "memory" / "config_manager.py").read_text(encoding="utf-8")
wake_source = (root / "core" / "wake_word.py").read_text(encoding="utf-8")
ui_source = (root / "ui.py").read_text(encoding="utf-8")
assert 'silent_v2_news_migration_done' in config_source and 'morning_brief_enabled=False' in config_source
assert 'self.audio_in_queue   = asyncio.Queue()' in main_source
assert 'Never drop speech PCM' in main_source
assert 'self.out_queue        = asyncio.Queue(maxsize=100)' in main_source
assert 'SYS: SILENT V2 online.' in main_source
assert 'Hey Jarvis' not in main_source and 'Hey Jarvis' not in wake_source
assert 'self._ai_name_lc = "silent"' in ui_source
assert 'same language and script the user used' in prompt_source
print("PASS integration: startup news defaults OFF")
print("PASS integration: microphone queue bounded; playback queue preserves every generated audio slice")
print("PASS integration: SILENT V2 online branding and multilingual response policy configured")

from core.silent_bridge import _RESOURCE_MANAGER, ResourceMode
assert _RESOURCE_MANAGER.mode == ResourceMode.LOW_MEMORY
assert _RESOURCE_MANAGER.max_concurrent == 1
print("PASS integration: shared action resource manager defaults to Low-Memory mode")

from actions.terminal import is_safe_read_only
assert is_safe_read_only("python --version")
assert not is_safe_read_only("python setup.py install")
print("PASS integration: legacy read-only classifier remains available")

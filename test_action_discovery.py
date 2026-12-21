"""Regression: action discovery and real registry/task-bridge dispatch."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import platform

from core.action_loader import discover_actions

messages = []
# A headless Linux test host cannot import PyAutoGUI-dependent modules. Capture
# those expected environment-only traces; Windows desktop runtime is tested by user.
with redirect_stderr(StringIO()):
    registry = discover_actions(Path(__file__).with_name("actions"), reserved_names=set(), logger=messages.append)
assert registry.has("open_app"), messages
assert registry.has("file_controller"), messages
assert registry.has("terminal"), messages
assert registry.has("web_search"), messages
assert len(registry.names()) >= 15, sorted(registry.names())
assert not any("cannot access local variable 'importlib'" in m for m in messages), messages

# Run the actual tool registry -> policy -> task engine -> handler route, while
# replacing the OS launcher so this test never opens a real application.
import actions.open_app as open_app_module
launcher_key = platform.system()
original_launcher = open_app_module._OS_LAUNCHERS[launcher_key]
try:
    open_app_module._OS_LAUNCHERS[launcher_key] = lambda _name: True
    result = registry.run("open_app", {"app_name": "TestApp"}, {})
    assert result == "Opened TestApp.", result
finally:
    open_app_module._OS_LAUNCHERS[launcher_key] = original_launcher

# Verify file-hint search goes through the same registry and task bridge.
with TemporaryDirectory(dir=Path.home()) as tmp:
    root = Path(tmp)
    (root / "College_Assignment_Final.pdf").write_text("sample", encoding="utf-8")
    result = registry.run("file_controller", {
        "action": "find", "path": str(root), "name": "college assignment"
    }, {})
    assert "College_Assignment_Final.pdf" in result, result

print(f"PASS action discovery: {len(registry.names())} actions loaded in this host")
print("PASS action execution: open_app and file_controller ran through registry + task bridge without approval")

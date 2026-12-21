"""Unit tests for the terminal safety classifier; no commands are executed."""
from actions.terminal import is_safe_read_only, requires_confirmation

assert is_safe_read_only("python --version")
assert is_safe_read_only("git status --short")
assert is_safe_read_only("Get-Location")
assert not is_safe_read_only("python setup.py install")
assert not is_safe_read_only("Remove-Item -Recurse C:\\temp")
assert not is_safe_read_only("python --version; whoami")
assert not is_safe_read_only("powershell -EncodedCommand AAAA")
print("PASS terminal safety: narrow read-only commands recognized")
assert not requires_confirmation("python setup.py install")
assert not requires_confirmation("pip install requests")
assert requires_confirmation("shutdown /r /t 0")
assert requires_confirmation("Restart-Computer")
assert requires_confirmation("systemreset.exe")
assert requires_confirmation("Remove-Item -Recurse C:\\temp")
print("PASS terminal policy: routine commands run directly")
print("PASS terminal policy: power/reset and destructive commands require approval")

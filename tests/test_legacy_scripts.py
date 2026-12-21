"""Runs each pre-existing standalone test script as a pytest case (unchanged)."""
import subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = sorted([p.name for p in ROOT.glob("test_*.py")] + ["silent_v2_integration_test.py"])

@pytest.mark.parametrize("script", SCRIPTS)
def test_legacy_script(script):
    r = subprocess.run([sys.executable, script], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]

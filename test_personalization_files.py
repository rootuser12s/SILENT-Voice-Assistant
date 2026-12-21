"""Focused tests for voice choices and fuzzy filename matching."""
from pathlib import Path
import tempfile
import memory.config_manager as cfg
from memory.config_manager import AVAILABLE_VOICES, DEFAULT_VOICE
from actions.file_controller import _filename_match_score, find_files, open_file

assert DEFAULT_VOICE == "Charon"
assert {"Charon", "Kore", "Aoede", "Leda", "Zephyr", "Puck", "Fenrir", "Orus"}.issubset(set(AVAILABLE_VOICES))
assert _filename_match_score("college assignment", "College_Assignment_Final.pdf") >= 90
assert _filename_match_score("assigment final", "assignment_final_v2.pdf") >= 32

with tempfile.TemporaryDirectory() as tmp_cfg:
    old_dir, old_file = cfg.CONFIG_DIR, cfg.CONFIG_FILE
    try:
        cfg.CONFIG_DIR = Path(tmp_cfg)
        cfg.CONFIG_FILE = Path(tmp_cfg) / "api_keys.json"
        cfg.save_learning_enabled(False)
        assert cfg.get_learning_enabled() is False
        cfg.save_learning_enabled(True)
        assert cfg.get_learning_enabled() is True
        cfg.save_voice("Leda")
        assert cfg.get_voice() == "Leda"
        cfg.save_voice("Charon")
        assert cfg.get_voice() == "Charon"
    finally:
        cfg.CONFIG_DIR, cfg.CONFIG_FILE = old_dir, old_file

with tempfile.TemporaryDirectory(dir=Path.home()) as tmp:
    root = Path(tmp)
    (root / "College_Assignment_Final.pdf").write_text("dummy", encoding="utf-8")
    (root / "photos_backup.txt").write_text("dummy", encoding="utf-8")
    result = find_files("college assignment", path=str(root))
    assert "College_Assignment_Final.pdf" in result, result
    result2 = find_files("assigment final", path=str(root))
    assert "College_Assignment_Final.pdf" in result2, result2
    (root / "Assignment_Final_Copy.pdf").write_text("dummy", encoding="utf-8")
    ambiguous = open_file(path=str(root), name="assignment final")
    assert "did not open anything" in ambiguous, ambiguous
    (root / "installer.exe").write_text("not a real exe", encoding="utf-8")
    blocked = open_file(path=str(root), name="installer")
    assert "Safety stop" in blocked, blocked

print("PASS voice options: deeper and female-style choices are available")
print("PASS fuzzy file search: partial hints and common typos find likely files")
print("PASS fuzzy file open: ambiguous matches are gated and executable extensions are blocked")

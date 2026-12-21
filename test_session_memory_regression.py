from pathlib import Path
import tempfile
import json

root = Path(__file__).resolve().parent
mm = (root / 'memory' / 'memory_manager.py').read_text(encoding='utf-8')
main = (root / 'main.py').read_text(encoding='utf-8')
checks = {
    'recent session summaries are included in the next prompt': '[RECENT SESSION MEMORY' in mm and 'session_rows[-5:]' in mm,
    'session memory is bounded instead of injecting an unlimited archive': '_SESSION_MAX = 20' in mm and 'summary[:700]' in mm,
    'session summaries capture decisions and unfinished work': 'unresolved issues' in main and 'next useful step' in main,
    'session summarization excludes secrets': 'Do not include secrets, API keys, passwords' in main,
}
for label, ok in checks.items():
    print(('PASS' if ok else 'FAIL') + ' ' + label)
if not all(checks.values()):
    raise SystemExit(1)

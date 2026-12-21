"""Atomic local file edits with timestamped backups and optional verification."""
from __future__ import annotations
import os
import shutil
import tempfile
import hashlib
from datetime import datetime
from pathlib import Path

BACKUP_DIR_NAME = ".silent_backups"


def safe_write_text(path: str | Path, content: str, *, backup: bool = True) -> dict:
    """Write text atomically. Existing files are backed up before replacement."""
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    backup_path = None
    if target.exists() and backup:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        parent_key = hashlib.sha256(str(target.parent).encode("utf-8")).hexdigest()[:16]
        backup_dir = Path.home() / ".silent_v2" / "backups" / parent_key
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_dir / f"{target.name}.{stamp}.bak"
        shutil.copy2(target, backup_path)
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, target)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        if backup_path and backup_path.exists():
            shutil.copy2(backup_path, target)
        raise
    return {"path": str(target), "backup": str(backup_path) if backup_path else None,
            "bytes": target.stat().st_size}

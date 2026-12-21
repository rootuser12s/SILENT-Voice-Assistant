"""
core/system_indexer.py — Startup Workspace File Indexer & Smart Auto-Pruning Memory.

1. SystemWorkspaceIndexer:
   - Scans user workspace directories (Desktop, Documents, Downloads, or configured roots)
     with bounded depth and file count (skipping OS/system/cache folders) so SILENT knows
     where important files and projects are located without scanning system internals.
   - Persists compact JSON index (`memory/system_index.json`) and supports instant search.

2. Smart Memory Pruner (`prune_unimportant_data`):
   - Periodically removes stale, low-importance temporary entries, scratch logs, and
     duplicate noise while preserving high-importance user facts, preferences, and projects.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Optional

_SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv", "env",
    "AppData", "Windows", "Program Files", "Program Files (x86)",
    "$Recycle.Bin", "System Volume Information", ".cache", ".npm",
    "site-packages", "dist", "build",
}


class SystemWorkspaceIndexer:
    """Fast, bounded local file & project indexer with smart memory pruning."""

    def __init__(
        self,
        index_path: Optional[Path] = None,
        scan_roots: Optional[list[Path]] = None,
        max_depth: int = 3,
        max_files: int = 3000,
    ):
        base = Path(__file__).resolve().parent.parent
        self._index_path = index_path or (base / "memory" / "system_index.json")
        self._scan_roots = scan_roots
        self._max_depth = max(1, int(max_depth))
        self._max_files = max(100, int(max_files))
        self._lock = threading.Lock()
        self._entries: list[dict] = []
        self._last_scan_ts: float = 0.0
        self._load()

    def _default_roots(self) -> list[Path]:
        home = Path.home()
        candidates = [
            home / "Desktop",
            home / "Documents",
            home / "Downloads",
            home / "Projects",
            Path(__file__).resolve().parent.parent,
        ]
        return [p for p in candidates if p.exists() and p.is_dir()]

    def _load(self) -> None:
        try:
            if self._index_path.exists():
                data = json.loads(self._index_path.read_text(encoding="utf-8"))
                self._entries = list(data.get("entries", []))
                self._last_scan_ts = float(data.get("last_scan_ts", 0.0))
        except Exception:
            self._entries = []

    def _save(self) -> None:
        try:
            self._index_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "last_scan_ts": self._last_scan_ts,
                "count": len(self._entries),
                "entries": self._entries,
            }
            self._index_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass

    def scan_now(self) -> dict:
        """Scan configured user folders and update the local workspace map."""
        roots = self._scan_roots if self._scan_roots is not None else self._default_roots()
        found: list[dict] = []
        seen_paths: set[str] = set()

        for root in roots:
            root_path = Path(root)
            if not root_path.exists():
                continue
            base_depth = len(root_path.parts)
            for dirpath, dirnames, filenames in os.walk(root_path):
                cur_depth = len(Path(dirpath).parts) - base_depth
                dirnames[:] = [
                    d for d in dirnames
                    if d not in _SKIP_DIRS and not d.startswith(".") and cur_depth < self._max_depth
                ]
                for fname in filenames:
                    if fname.startswith(".") or fname.endswith((".pyc", ".tmp", ".log", ".bak")):
                        continue
                    full = Path(dirpath) / fname
                    sfull = str(full)
                    if sfull in seen_paths:
                        continue
                    seen_paths.add(sfull)
                    try:
                        st = full.stat()
                        found.append({
                            "name": fname,
                            "ext": full.suffix.lower(),
                            "path": sfull,
                            "size": st.st_size,
                            "mtime": round(st.st_mtime, 1),
                        })
                    except Exception:
                        continue
                    if len(found) >= self._max_files:
                        break
                if len(found) >= self._max_files:
                    break

        with self._lock:
            self._entries = found
            self._last_scan_ts = time.time()
            self._save()
        return {"indexed_files": len(found), "roots_scanned": [str(r) for r in roots]}

    def start_background_scan(self) -> None:
        threading.Thread(target=self.scan_now, name="SilentWorkspaceScanner", daemon=True).start()

    def search(self, query: str, limit: int = 12) -> list[dict]:
        """Instant case-insensitive lookup across indexed files and folders."""
        q = str(query or "").strip().lower()
        if not q:
            return []
        tokens = [t for t in q.split() if t]
        with self._lock:
            entries = list(self._entries)
        scored = []
        for e in entries:
            name_l = e["name"].lower()
            path_l = e["path"].lower()
            if all(t in name_l or t in path_l for t in tokens):
                score = 2 if q in name_l else 1
                scored.append((score, e["mtime"], e))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [item[2] for item in scored[:limit]]

    def prune_unimportant_data(
        self,
        memory_items: list[dict],
        max_age_days: float = 14.0,
        min_importance: int = 3,
    ) -> tuple[list[dict], int]:
        """
        Remove stale, low-importance, or duplicate noise entries while keeping
        important user facts, preferences, and active projects intact.
        Returns (kept_items, removed_count).
        """
        now = time.time()
        cutoff = now - (max_age_days * 86400.0)
        kept: list[dict] = []
        seen_texts: set[str] = set()
        removed = 0

        for item in memory_items or []:
            importance = int(item.get("importance", 3))
            pinned = bool(item.get("pinned", False))
            ts = float(item.get("timestamp", now))
            norm_text = " ".join(str(item.get("text", "")).lower().split())

            # Always keep pinned or high-importance entries
            if pinned or importance >= min_importance:
                if norm_text and norm_text in seen_texts:
                    removed += 1
                    continue
                if norm_text:
                    seen_texts.add(norm_text)
                kept.append(item)
                continue

            # Low-importance entries expire once older than max_age_days or if empty/duplicate
            if not norm_text or ts < cutoff or norm_text in seen_texts:
                removed += 1
                continue
            seen_texts.add(norm_text)
            kept.append(item)

        return kept, removed


_INDEXER_LOCK = threading.Lock()
_SHARED_INDEXER: Optional[SystemWorkspaceIndexer] = None


def get_system_indexer() -> SystemWorkspaceIndexer:
    global _SHARED_INDEXER
    with _INDEXER_LOCK:
        if _SHARED_INDEXER is None:
            _SHARED_INDEXER = SystemWorkspaceIndexer()
        return _SHARED_INDEXER

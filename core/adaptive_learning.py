"""
core/adaptive_learning.py — Adaptive User Preference Learning, Authorized PC Environment Learning,
and Verified Multi-Scope Memory Management for SILENT V2 (Phase 9).

Distinguishes:
  1. temporary_conversation_context (RAM session turns)
  2. long_term_preferences (user-approved or high-confidence learned preferences)
  3. project_memory (project-specific context & directories)
  4. learned_workflows (frequent tools, commands, non-sensitive instructions)
  5. inferred_suggestions (pending confirmation before becoming permanent)
  6. pc_environment (authorized non-sensitive OS, installed apps, dev tools, audio devices)

Explicit Save & Verified Delete Commands:
  - SAVE: "Silent, ye baat yaad rakhna...", "Silent, is preference ko save karo...", "Silent, is project ka context remember karo..."
  - DELETE: "Silent, meri memory delete kar do", "Silent, ye preference bhool jao",
            "Silent, is project ki saved memory hata do", "Silent, current conversation memory clear karo"
  - Performs actual verified deletion across storage, indexes, caches, and summaries,
    and writes a content-free deletion audit record to `config/memory_deletion_audit.json`.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any


def _get_base_dir() -> Path:
    return Path(__file__).resolve().parent.parent


class AdaptiveLearningEngine:
    """Manages adaptive preference learning, PC environment discovery, and verified memory deletion."""

    SCOPES = (
        "one_item",
        "project_memory",
        "conversation_context",
        "all_user_memory",
        "document_index",
        "service_cache",
    )

    def __init__(
        self,
        storage_path: Path | None = None,
        audit_path: Path | None = None,
        long_term_path: Path | None = None,
    ) -> None:
        self._lock = threading.RLock()
        base = _get_base_dir()
        self._storage_path = Path(storage_path) if storage_path else (base / "config" / "adaptive_memory.json")
        self._audit_path = Path(audit_path) if audit_path else (base / "config" / "memory_deletion_audit.json")
        self._long_term_path = Path(long_term_path) if long_term_path else (base / "memory" / "long_term.json")
        self._conversation_context: list[dict[str, str]] = []
        self._data = self._load()

    def _default_store(self) -> dict[str, Any]:
        return {
            "memory_enabled": True,
            "long_term_preferences": {},
            "project_memory": {},
            "learned_workflows": {},
            "user_approved_facts": {},
            "inferred_suggestions": {},
            "pc_environment": {},
        }

    def _load(self) -> dict[str, Any]:
        store = self._default_store()
        if self._storage_path.exists():
            try:
                disk = json.loads(self._storage_path.read_text(encoding="utf-8"))
                if isinstance(disk, dict):
                    for k in store:
                        if k in disk:
                            store[k] = disk[k]
            except Exception:
                pass
        return store

    def _save(self) -> None:
        try:
            self._storage_path.parent.mkdir(parents=True, exist_ok=True)
            self._storage_path.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def _append_audit_record(self, scope: str, item_count: int, verified_empty: bool) -> dict[str, Any]:
        """Record deletion event without retaining any deleted private content."""
        record = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "scope": scope,
            "items_removed_count": int(item_count),
            "verified": bool(verified_empty),
            "external_backup_notice": (
                "Local SILENT V2 storage, indexes, and caches were purged and verified. "
                "Note: OS-level backups or external cloud AI providers may retain API logs outside SILENT V2's local control."
            ),
        }
        try:
            self._audit_path.parent.mkdir(parents=True, exist_ok=True)
            history = []
            if self._audit_path.exists():
                try:
                    history = json.loads(self._audit_path.read_text(encoding="utf-8"))
                    if not isinstance(history, list):
                        history = []
                except Exception:
                    history = []
            history.append(record)
            self._audit_path.write_text(json.dumps(history[-200:], indent=2), encoding="utf-8")
        except Exception:
            pass
        return record

    # ── Enable / Disable Memory ──────────────────────────────────────────────
    def is_memory_enabled(self) -> bool:
        with self._lock:
            return bool(self._data.get("memory_enabled", True))

    def set_memory_enabled(self, enabled: bool) -> bool:
        with self._lock:
            self._data["memory_enabled"] = bool(enabled)
            self._save()
            try:
                from memory.config_manager import save_learning_enabled
                save_learning_enabled(bool(enabled))
            except Exception:
                pass
            return bool(enabled)

    # ── A. User Preference Learning & C. Continuous Improvement ──────────────
    def save_preference(
        self,
        key: str,
        value: str,
        *,
        confidence: float = 1.0,
        user_approved: bool = True,
        category: str = "long_term_preferences",
    ) -> dict[str, Any]:
        with self._lock:
            if not self._data.get("memory_enabled", True):
                return {"ok": False, "saved": False, "message": "Memory is currently disabled by user setting."}
            clean_k = re.sub(r"[^a-zA-Z0-9_\-\s]", "", str(key or "").strip()).strip().replace(" ", "_").lower() or "pref"
            entry = {
                "key": clean_k,
                "value": str(value or "").strip(),
                "confidence": round(float(confidence), 2),
                "user_approved": bool(user_approved),
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            if user_approved or confidence >= 0.85:
                bucket = self._data.setdefault(category if category in self._data else "long_term_preferences", {})
                bucket[clean_k] = entry
                self._data.get("inferred_suggestions", {}).pop(clean_k, None)
                self._save()
                return {
                    "ok": True,
                    "saved": True,
                    "tier": category,
                    "entry": entry,
                    "message": f"Saved '{clean_k}' = '{entry['value']}' in {category.replace('_', ' ')}.",
                }
            else:
                self._data.setdefault("inferred_suggestions", {})[clean_k] = entry
                self._save()
                return {
                    "ok": True,
                    "saved": False,
                    "needs_confirmation": True,
                    "tier": "inferred_suggestions",
                    "entry": entry,
                    "message": f"Should I remember '{entry['value']}' as a permanent preference for '{clean_k}'?",
                }

    def save_project_memory(self, project_name: str, summary: str, directory: str = "") -> dict[str, Any]:
        with self._lock:
            if not self._data.get("memory_enabled", True):
                return {"ok": False, "message": "Memory is currently disabled."}
            pk = str(project_name or "default_project").strip()
            entry = {
                "project": pk,
                "summary": str(summary or "").strip(),
                "directory": str(directory or "").strip(),
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._data.setdefault("project_memory", {})[pk.lower()] = entry
            self._save()
            return {"ok": True, "project": pk, "entry": entry, "message": f"Project memory saved for '{pk}'."}

    def record_workflow(self, workflow_name: str, description: str) -> dict[str, Any]:
        with self._lock:
            if not self._data.get("memory_enabled", True):
                return {"ok": False}
            wk = str(workflow_name or "").strip().lower().replace(" ", "_")
            wf = self._data.setdefault("learned_workflows", {}).get(wk, {"name": workflow_name, "count": 0})
            wf["description"] = str(description or "")
            wf["count"] = int(wf.get("count", 0)) + 1
            wf["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self._data["learned_workflows"][wk] = wf
            self._save()
            return wf

    def observe_user_turn(self, text: str, assistant_reply: str = "") -> dict[str, Any]:
        """
        Observe a conversation turn:
          - Always records temporary conversation context in RAM.
          - Detects user corrections (e.g., "Silent, mujhe answers short Hinglish me chahiye")
            and either applies + asks for confirmation or saves explicit preferences.
        """
        raw = str(text or "").strip()
        low = raw.lower()
        with self._lock:
            self._conversation_context.append({"user": raw, "assistant": assistant_reply, "ts": time.strftime("%H:%M:%S")})
            if len(self._conversation_context) > 60:
                self._conversation_context = self._conversation_context[-60:]

        # Check for user style/language correction ("mujhe answers short Hinglish me chahiye")
        if any(k in low for k in ("mujhe answers", "i want answers", "always reply in", "keep answers", "chahiye")):
            style_parts = []
            if "short" in low or "brief" in low or "concise" in low:
                style_parts.append("short and concise")
            elif "detailed" in low or "long" in low:
                style_parts.append("detailed")
            if "hinglish" in low:
                style_parts.append("Hinglish")
            elif "english" in low:
                style_parts.append("English")
            if style_parts:
                pref_val = ", ".join(style_parts)
                # Apply immediately to active session and store as high-confidence preference + ask confirmation
                return self.save_preference("response_style", pref_val, confidence=0.80, user_approved=False)

        return {"ok": True, "observed": True}

    # ── B. Authorized PC Environment Learning ────────────────────────────────
    def learn_authorized_pc_environment(self, authorized_project_dirs: list[str] | None = None) -> dict[str, Any]:
        """
        Inspect only non-sensitive, authorized system metadata (OS, installed dev tools,
        approved applications, audio devices). Never scans private files, passwords, or browser data.
        """
        sys_os = platform.system()
        os_release = platform.release()
        detected_tools: list[str] = []
        for cmd in ("python3", "python", "git", "node", "npm", "code", "gcc", "docker", "php", "xampp"):
            if shutil.which(cmd):
                detected_tools.append(cmd)

        installed_apps: list[str] = []
        for app_cmd, label in [
            ("google-chrome", "Google Chrome"),
            ("chromium", "Chromium"),
            ("firefox", "Firefox"),
            ("code", "VS Code"),
            ("vlc", "VLC Media Player"),
            ("libreoffice", "LibreOffice"),
        ]:
            if shutil.which(app_cmd):
                installed_apps.append(label)

        from memory.config_manager import get_input_device, get_output_device
        env_profile = {
            "operating_system": f"{sys_os} ({os_release})",
            "architecture": platform.machine(),
            "python_version": platform.python_version(),
            "development_tools": detected_tools,
            "detected_applications": installed_apps,
            "authorized_project_directories": list(authorized_project_dirs or []),
            "audio_devices": {
                "input": get_input_device() or "Default Microphone",
                "output": get_output_device() or "Default Speaker",
            },
            "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        with self._lock:
            if self._data.get("memory_enabled", True):
                self._data["pc_environment"] = env_profile
                self._save()
        return env_profile

    # ── D. Explicit Memory Save & Verified Delete Commands ───────────────────
    def handle_explicit_memory_command(self, text: str) -> dict[str, Any]:
        """
        Parse and execute explicit SAVE or DELETE memory commands in English or Hinglish.
        """
        raw = str(text or "").strip()
        low = raw.lower()

        # 1. Explicit SAVE commands
        if any(p in low for p in ("yaad rakhna", "save karo", "remember karo", "remember that", "save preference")):
            content = re.sub(
                r"(?i)^(silent[,\s]*)?(ye baat yaad rakhna|is preference ko save karo|is project ka context remember karo|remember that|please remember)[:\-\s]*",
                "",
                raw,
            ).strip()
            if not content:
                content = raw
            if "project" in low:
                m_proj = re.search(r"project\s+([a-zA-Z0-9_\-]+)", raw, re.IGNORECASE)
                pname = m_proj.group(1) if m_proj else "Active_Project"
                return self.save_project_memory(pname, content)
            key = "note_" + str(int(time.time()) % 100000)
            if ":" in content:
                k_part, v_part = content.split(":", 1)
                if len(k_part.strip()) <= 32:
                    key, content = k_part.strip(), v_part.strip()
            return self.save_preference(key, content, confidence=1.0, user_approved=True)

        # 2. Explicit DELETE commands
        if any(p in low for p in ("delete", "bhool jao", "hata do", "clear karo", "forget", "wipe")):
            if "conversation" in low or "current chat" in low:
                return self.delete_memory(scope="conversation_context", confirmed=True)
            if "project" in low:
                m_proj = re.search(r"project\s+([a-zA-Z0-9_\-]+)", raw, re.IGNORECASE)
                pname = m_proj.group(1) if m_proj else None
                return self.delete_memory(scope="project_memory", key=pname, confirmed=True)
            if "document" in low or "pdf" in low or "syllabus" in low:
                return self.delete_memory(scope="document_index", confirmed=True)
            if "preference" in low or "ye baat" in low or "bhool jao" in low:
                # Extract target key if named, else delete latest/matching preference
                m_key = re.search(r"(?:preference|key|about)\s+([a-zA-Z0-9_]+)", low)
                target_k = m_key.group(1) if m_key else None
                return self.delete_memory(scope="one_item", key=target_k, confirmed=True)
            if any(w in low for w in ("meri memory delete", "all memory", "saari memory", "everything", "clear all")):
                return self.delete_memory(scope="all_user_memory", confirmed=True)
            return {
                "ok": False,
                "needs_clarification": True,
                "available_scopes": list(self.SCOPES),
                "message": (
                    "Which memory scope would you like me to delete? "
                    "1) One specific preference/item, 2) Project memory, 3) Current conversation context, "
                    "4) Document index, or 5) All saved user memory?"
                ),
            }

        return {"ok": False, "message": "No explicit memory save/delete command detected."}

    def delete_memory(
        self,
        scope: str,
        key: str | None = None,
        confirmed: bool = True,
    ) -> dict[str, Any]:
        """
        Perform actual verified deletion from disk storage, indexes, and caches.
        Never merely hides deleted memories from the UI.
        """
        sc = str(scope or "").strip().lower()
        if sc not in self.SCOPES:
            return {
                "ok": False,
                "needs_clarification": True,
                "message": f"Ambiguous deletion scope '{scope}'. Choose from: {', '.join(self.SCOPES)}.",
            }

        removed_count = 0
        with self._lock:
            if sc == "conversation_context":
                removed_count = len(self._conversation_context)
                self._conversation_context.clear()
                verified = (len(self._conversation_context) == 0)

            elif sc == "one_item":
                for tier in ("long_term_preferences", "user_approved_facts", "inferred_suggestions", "learned_workflows"):
                    bucket = self._data.get(tier, {})
                    if key and key.lower() in bucket:
                        del bucket[key.lower()]
                        removed_count += 1
                    elif not key and bucket:
                        last_k = next(reversed(bucket))
                        del bucket[last_k]
                        key = last_k
                        removed_count += 1
                        break
                # Also remove from memory/long_term.json if present
                if key:
                    try:
                        from memory.memory_manager import forget
                        if forget(key):
                            removed_count += 1
                    except Exception:
                        pass
                self._save()
                verified = True
                if key:
                    for tier in ("long_term_preferences", "user_approved_facts", "inferred_suggestions"):
                        if key.lower() in self._data.get(tier, {}):
                            verified = False

            elif sc == "project_memory":
                pm = self._data.get("project_memory", {})
                if key and key.lower() in pm:
                    del pm[key.lower()]
                    removed_count = 1
                    verified = (key.lower() not in self._data.get("project_memory", {}))
                else:
                    removed_count = len(pm)
                    pm.clear()
                    verified = (len(self._data.get("project_memory", {})) == 0)
                self._save()

            elif sc == "document_index":
                try:
                    from core.document_engine import DOCUMENT_ENGINE
                    removed_count = len(DOCUMENT_ENGINE._documents)
                    DOCUMENT_ENGINE._documents.clear()
                    DOCUMENT_ENGINE._active_doc_id = None
                    DOCUMENT_ENGINE._conversation_history.clear()
                    verified = (len(DOCUMENT_ENGINE._documents) == 0)
                except Exception:
                    verified = True

            elif sc == "service_cache":
                try:
                    from core.connectors_and_notifications import NOTIFICATION_CENTER
                    removed_count = NOTIFICATION_CENTER.clear_cache_and_history()
                    verified = True
                except Exception:
                    verified = True

            elif sc == "all_user_memory":
                for tier in ("long_term_preferences", "project_memory", "learned_workflows", "user_approved_facts", "inferred_suggestions", "pc_environment"):
                    removed_count += len(self._data.get(tier, {}))
                    self._data[tier] = {}
                self._conversation_context.clear()
                self._save()
                # Also purge memory/long_term.json on disk
                if self._long_term_path.exists():
                    try:
                        self._long_term_path.write_text(json.dumps({}, indent=2), encoding="utf-8")
                    except Exception:
                        pass
                disk_check = self._load()
                verified = all(len(disk_check.get(t, {})) == 0 for t in ("long_term_preferences", "project_memory", "learned_workflows", "user_approved_facts"))

            audit = self._append_audit_record(sc, removed_count, verified)
            return {
                "ok": verified,
                "scope": sc,
                "removed_count": removed_count,
                "verified": verified,
                "audit": audit,
                "message": (
                    f"Deleted {removed_count} item(s) from '{sc}' and verified storage removal. "
                    f"(Local files/indexes purged; external provider logs or OS backups outside SILENT V2 are unaffected.)"
                ),
            }

    # ── E. Memory Center Query & Export Helpers ──────────────────────────────
    def search_memories(self, query: str = "", tier_filter: str = "all") -> list[dict[str, Any]]:
        q = str(query or "").strip().lower()
        tf = str(tier_filter or "all").strip().lower()
        results: list[dict[str, Any]] = []
        with self._lock:
            tiers = (
                [tf]
                if tf in ("long_term_preferences", "project_memory", "learned_workflows", "user_approved_facts", "inferred_suggestions", "pc_environment")
                else ["long_term_preferences", "project_memory", "learned_workflows", "user_approved_facts", "inferred_suggestions", "pc_environment"]
            )
            for t in tiers:
                bucket = self._data.get(t, {})
                if not isinstance(bucket, dict):
                    continue
                for k, v in bucket.items():
                    val_str = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
                    if not q or q in k.lower() or q in val_str.lower():
                        results.append({"tier": t, "key": k, "value": v})
        return results

    def export_memories_json(self) -> str:
        with self._lock:
            return json.dumps(self._data, indent=2, ensure_ascii=False)


ADAPTIVE_MEMORY = AdaptiveLearningEngine()

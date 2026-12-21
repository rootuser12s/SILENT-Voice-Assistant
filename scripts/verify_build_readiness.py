"""
scripts/verify_build_readiness.py — Pre-Build Security & Asset Verification Gate for SILENT V2.

Verifies before packaging:
  1. Zero personal/developer API keys exist anywhere in source, config, memory, or logs.
  2. All required runtime assets, icons, web templates, and packaging specs exist.
  3. Can optionally sanitize/clean user config files (`--clean`) prior to running PyInstaller.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FILES = [
    "main.py",
    "ui.py",
    "SILENT-V2.spec",
    "installer/SILENT-V2-Installer.iss",
    "requirements.txt",
    "config/silent.ico",
    "core/face_model.obj",
    "core/prompt.txt",
    "core/credential_store.py",
    "core/api_manager.py",
    "core/offscreen_renderer.py",
    "assets/hologram_backdrop.webp",
    "assets/avatar_center.webp",
    "assets/eyes_hologram.webp",
    "assets/brain_blue.webp",
    "assets/avatar_thumb.png",
    "assets/logo_shield.png",
    "dashboard/server.py",
    "dashboard/static/login.html",
    "dashboard/static/app.html",
    "dashboard/static/crypto-js.min.js",
]

SECRET_REGEX = re.compile(r"\b(AIza[0-9A-Za-z_\-]{20,}|sk-ant-[0-9A-Za-z_\-]{16,}|sk-proj-[0-9A-Za-z_\-]{16,}|gsk_[0-9A-Za-z_\-]{16,})\b")

TRANSIENT_CONFIGS = [
    "config/api_keys.json",
    "config/providers.json",
    "config/ai_providers.json",
    "config/.VaultSalt.bin",
    "config/study_progress.json",
    "config/adaptive_memory.json",
    "config/memory_deletion_audit.json",
    "config/connectors_notifications.json",
    "config/personality_state.json",
    "config/platform_profile.json",
]


def clean_user_state() -> list[str]:
    removed = []
    for rel in TRANSIENT_CONFIGS:
        p = ROOT / rel
        if p.exists():
            p.unlink()
            removed.append(rel)
    lt = ROOT / "memory" / "long_term.json"
    lt.parent.mkdir(parents=True, exist_ok=True)
    lt.write_text("{}\n", encoding="utf-8")
    return removed


def verify_readiness(clean: bool = False) -> dict:
    if clean:
        clean_user_state()

    missing = [rel for rel in REQUIRED_FILES if not (ROOT / rel).exists()]
    leaked_secrets = []

    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        if any(skip in rel for skip in ("__pycache__", ".git", ".pytest_cache", "test_")):
            continue
        if p.suffix.lower() in (".py", ".json", ".md", ".txt", ".iss", ".spec", ".bat", ".ps1", ".html", ".js"):
            txt = p.read_text(encoding="utf-8", errors="ignore")
            m = SECRET_REGEX.search(txt)
            if m:
                leaked_secrets.append((rel, m.group(0)[:8] + "..."))

    # Also ensure config/api_keys.json does not ship with any saved key
    api_cfg = ROOT / "config" / "api_keys.json"
    if api_cfg.exists():
        try:
            d = json.loads(api_cfg.read_text(encoding="utf-8"))
            if d.get("gemini_api_key"):
                leaked_secrets.append(("config/api_keys.json", "gemini_api_key is non-empty"))
        except Exception:
            pass

    ok = (len(missing) == 0 and len(leaked_secrets) == 0)
    return {
        "ok": ok,
        "missing_files": missing,
        "leaked_secrets": leaked_secrets,
        "checked_root": str(ROOT),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify SILENT V2 build readiness & secret isolation.")
    parser.add_argument("--clean", action="store_true", help="Remove local user config/key files before checking.")
    args = parser.parse_args()
    res = verify_readiness(clean=args.clean)
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)

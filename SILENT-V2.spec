# -*- mode: python ; coding: utf-8 -*-
"""
SILENT-V2.spec — Maintainable PyInstaller Build Specification for SILENT V2.

Builds the standalone Windows desktop application (`dist/SILENT-V2/SILENT-V2.exe`
and `dist/SILENT-V2.exe`) with:
  - Embedded Python runtime and all required GUI (PyQt6), Audio, Vision, Document,
    and AI Provider libraries.
  - Complete holographic artwork (`assets/*`), local mobile companion templates
    (`dashboard/static/*`), 3D face mesh (`core/face_model.obj`), system prompt
    (`core/prompt.txt`), and application icon (`config/silent.ico`).
  - Strict exclusion of developer/user API keys (`config/api_keys.json`,
    `config/providers.json`, `config/.VaultSalt.bin`, `memory/long_term.json`,
    `logs/*`, `.env`, test files).
"""

import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

SPEC_ROOT = Path(SPECPATH).resolve()

# ── 1. Security Gate: Refuse to package if any secret config file is staged ──
FORBIDDEN_USER_FILES = [
    SPEC_ROOT / "config" / "api_keys.json",
    SPEC_ROOT / "config" / "providers.json",
    SPEC_ROOT / "config" / ".VaultSalt.bin",
    SPEC_ROOT / ".env",
]
for fpath in FORBIDDEN_USER_FILES:
    if fpath.exists():
        txt = fpath.read_text(encoding="utf-8", errors="ignore")
        if any(tok in txt for tok in ("AIza", "sk-", "dpapi:", "enc:v1:")):
            raise SystemExit(
                f"[SECURITY BLOCK] Refusing to bundle user credential file: {fpath}. "
                "Run `python scripts/verify_build_readiness.py --clean` before building."
            )

# ── 2. Bundled Read-Only Application Data ────────────────────────────────────
datas = [
    (str(SPEC_ROOT / "config" / "silent.ico"), "config"),
    (str(SPEC_ROOT / "core" / "face_model.obj"), "core"),
    (str(SPEC_ROOT / "core" / "prompt.txt"), "core"),
    (str(SPEC_ROOT / "assets" / "hologram_backdrop.webp"), "assets"),
    (str(SPEC_ROOT / "assets" / "avatar_center.webp"), "assets"),
    (str(SPEC_ROOT / "assets" / "eyes_hologram.webp"), "assets"),
    (str(SPEC_ROOT / "assets" / "brain_blue.webp"), "assets"),
    (str(SPEC_ROOT / "assets" / "brain_command_center.webp"), "assets"),
    (str(SPEC_ROOT / "assets" / "avatar_thumb.png"), "assets"),
    (str(SPEC_ROOT / "assets" / "logo_shield.png"), "assets"),
    (str(SPEC_ROOT / "dashboard" / "static" / "login.html"), "dashboard/static"),
    (str(SPEC_ROOT / "dashboard" / "static" / "app.html"), "dashboard/static"),
    (str(SPEC_ROOT / "dashboard" / "static" / "crypto-js.min.js"), "dashboard/static"),
]

binaries = []
hiddenimports = (
    collect_submodules("actions")
    + collect_submodules("core")
    + collect_submodules("memory")
    + collect_submodules("plugins")
    + collect_submodules("dashboard")
    + collect_submodules("gui")
    + [
        "sqlite3",
        "ctypes",
        "ctypes.wintypes",
        "cryptography",
        "cryptography.fernet",
        "PIL",
        "PIL.Image",
        "PIL.ImageDraw",
        "PIL.ImageFont",
        "cv2",
        "numpy",
        "requests",
        "psutil",
        "qrcode",
        "pypdf",
        "docx",
        "pptx",
    ]
)

for pkg in ("PyQt6", "sounddevice", "edge_tts", "pyttsx3", "speech_recognition"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

excludes = [
    "pytest",
    "unittest",
    "tkinter",
    "matplotlib",
    "scipy",
    "IPython",
    "notebook",
]

a = Analysis(
    [str(SPEC_ROOT / "main.py")],
    pathex=[str(SPEC_ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=2,
)

# Remove any accidental .env, api_keys.json, or test files from the TOC
a.datas = [
    entry for entry in a.datas
    if not any(
        bad in entry[0].replace("\\", "/").lower()
        for bad in (
            "config/api_keys.json",
            "config/providers.json",
            "config/.vaultsalt.bin",
            "memory/long_term.json",
            "logs/",
            ".env",
        )
    )
]

pyz = PYZ(a.pure, a.zipped_data)

# One-directory build for fast startup & reliable DLL loading inside Inno Setup installer
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SILENT-V2",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(SPEC_ROOT / "config" / "silent.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SILENT-V2",
)

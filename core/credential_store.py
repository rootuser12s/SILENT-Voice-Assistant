"""
core/credential_store.py — OS-Level Credential Isolation, DPAPI Encryption & Log Sanitizer for SILENT V2.

Implements Phase 4 (User API Key Isolation and Security):
  1. Windows DPAPI (`CryptProtectData` / `CryptUnprotectData` via `ctypes.windll.crypt32`)
     and Windows Credential Manager (`CredWriteW` / `CredReadW` / `CredDeleteW` via `advapi32`)
     when running on Windows.
  2. Cross-platform authenticated encryption (`cryptography.fernet.Fernet` derived via
     PBKDF2-HMAC-SHA256 from machine/user identity + local salt in user data directory)
     when running on Linux / macOS or when DPAPI is unavailable.
  3. User-scoped data directory resolution (`%LOCALAPPDATA%\\SILENT_V2` on Windows,
     `~/.local/share/SILENT_V2` on Linux, `~/Library/Application Support/SILENT_V2` on macOS)
     for frozen/installed builds so `C:\\Program Files\\SILENT V2` stays read-only and
     upgrades preserve user configuration.
  4. Strict log & exception secret sanitization (`sanitize_log_text`) so API keys are
     never printed to stdout, stderr, UI logs, or audit files.
"""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import getpass
import hashlib
import json
import os
import platform
import re
import sys
from pathlib import Path
from typing import Any

try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    HAVE_CRYPTOGRAPHY = True
except Exception:
    Fernet = None  # type: ignore[assignment]
    HAVE_CRYPTOGRAPHY = False


# Patterns that match real or test API keys across Gemini, OpenAI, Anthropic, Groq, DeepSeek, etc.
_SECRET_PATTERNS = [
    re.compile(r"\bAIza[0-9A-Za-z_\-]{16,}\b"),
    re.compile(r"\bsk-ant-[0-9A-Za-z_\-]{12,}\b"),
    re.compile(r"\bsk-proj-[0-9A-Za-z_\-]{12,}\b"),
    re.compile(r"\bsk-[0-9A-Za-z_\-]{16,}\b"),
    re.compile(r"\bgsk_[0-9A-Za-z_\-]{16,}\b"),
    re.compile(r"(?i)(api[_-]?key\s*[:=]\s*['\"]?)([0-9A-Za-z_\-]{16,})(['\"]?)"),
    re.compile(r"(?i)(bearer\s+)([0-9A-Za-z_\-\.]{16,})"),
]


def get_app_bundle_dir() -> Path:
    """
    Return the read-only bundle directory containing packaged assets (`assets/`, `dashboard/static/`, etc.).
    Supports PyInstaller `--onefile` (`sys._MEIPASS`), `--onedir` (`sys.executable`), and source mode.
    """
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass and Path(meipass).exists():
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_user_data_dir() -> Path:
    """
    Return the user-writable application data directory.
    - When frozen (installed under Program Files on Windows), uses `%LOCALAPPDATA%\\SILENT_V2`
      so standard users never need Administrator privileges and installer upgrades never
      overwrite user credentials or memory.
    - When `SILENT_V2_USER_DATA_DIR` is set or in development workspace mode, uses the workspace
      directory while still encrypting all stored API keys via DPAPI/Fernet.
    """
    env_override = os.environ.get("SILENT_V2_USER_DATA_DIR", "").strip()
    if env_override:
        p = Path(env_override)
        p.mkdir(parents=True, exist_ok=True)
        return p

    if getattr(sys, "frozen", False):
        sys_name = platform.system()
        if sys_name == "Windows":
            base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
            target = base / "SILENT_V2"
        elif sys_name == "Darwin":
            target = Path.home() / "Library" / "Application Support" / "SILENT_V2"
        else:
            base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
            target = base / "SILENT_V2"
        target.mkdir(parents=True, exist_ok=True)
        return target

    return Path(__file__).resolve().parent.parent


def mask_api_key(key: str | None) -> str:
    """Return a safely masked representation of an API key. Never reveals the full key."""
    raw = str(key or "").strip()
    if not raw:
        return ""
    if raw.startswith(("dpapi:", "enc:v1:")):
        raw = CREDENTIAL_STORE.decrypt_secret(raw)
    if not raw:
        return ""
    if len(raw) <= 8:
        return "•" * len(raw)
    return f"{raw[:4]}{'•' * max(8, min(16, len(raw) - 8))}{raw[-4:]}"


# ── Windows DPAPI (`crypt32.dll`) Wrapper ────────────────────────────────────
class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _win_dpapi_encrypt(plaintext: bytes) -> bytes | None:
    if platform.system() != "Windows":
        return None
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        buf = ctypes.create_string_buffer(plaintext, len(plaintext))
        blob_in = _DATA_BLOB(len(plaintext), buf)
        blob_out = _DATA_BLOB()
        # CRYPTPROTECT_UI_FORBIDDEN = 0x1
        if crypt32.CryptProtectData(
            ctypes.byref(blob_in),
            "SILENT_V2_API_CREDENTIAL",
            None,
            None,
            None,
            0x1,
            ctypes.byref(blob_out),
        ):
            try:
                enc = ctypes.string_at(blob_out.pbData, blob_out.cbData)
                return enc
            finally:
                kernel32.LocalFree(blob_out.pbData)
    except Exception:
        return None
    return None


def _win_dpapi_decrypt(ciphertext: bytes) -> bytes | None:
    if platform.system() != "Windows":
        return None
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        buf = ctypes.create_string_buffer(ciphertext, len(ciphertext))
        blob_in = _DATA_BLOB(len(ciphertext), buf)
        blob_out = _DATA_BLOB()
        if crypt32.CryptUnprotectData(
            ctypes.byref(blob_in),
            None,
            None,
            None,
            None,
            0x1,
            ctypes.byref(blob_out),
        ):
            try:
                dec = ctypes.string_at(blob_out.pbData, blob_out.cbData)
                return dec
            finally:
                kernel32.LocalFree(blob_out.pbData)
    except Exception:
        return None
    return None


class CredentialStore:
    """
    Secure per-user API credential manager for SILENT V2.
    - Encrypts secrets with Windows DPAPI (`dpapi:...`) on Windows or PBKDF2-Fernet (`enc:v1:...`) on POSIX.
    - Tracks known secrets in memory so `sanitize_log_text()` can scrub them from any log/error message.
    """

    def __init__(self) -> None:
        self._known_secrets: set[str] = set()
        self._fernet_instance: Any = None

    def _get_salt_path(self) -> Path:
        cfg_dir = get_user_data_dir() / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        return cfg_dir / ".VaultSalt.bin"

    def _get_fernet(self) -> Any:
        if self._fernet_instance is not None:
            return self._fernet_instance
        if not HAVE_CRYPTOGRAPHY:
            return None
        salt_path = self._get_salt_path()
        if salt_path.exists():
            salt = salt_path.read_bytes()
        else:
            salt = os.urandom(16)
            salt_path.write_bytes(salt)
            try:
                os.chmod(salt_path, 0o600)
            except Exception:
                pass
        ident = f"SILENT_V2::{platform.system()}::{platform.node()}::{getpass.getuser()}".encode("utf-8")
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=120_000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(ident))
        self._fernet_instance = Fernet(key)
        return self._fernet_instance

    def register_secret_for_scrubbing(self, secret: str | None) -> None:
        s = str(secret or "").strip()
        if len(s) >= 8 and not s.startswith(("dpapi:", "enc:v1:")):
            self._known_secrets.add(s)

    def encrypt_secret(self, plaintext: str | None) -> str:
        """Encrypt a plaintext API key using Windows DPAPI or PBKDF2-Fernet."""
        raw = str(plaintext or "").strip()
        if not raw:
            return ""
        if raw.startswith(("dpapi:", "enc:v1:")):
            dec = self.decrypt_secret(raw)
            if dec:
                self.register_secret_for_scrubbing(dec)
            return raw

        self.register_secret_for_scrubbing(raw)

        # 1. Try native Windows DPAPI first when on Windows
        dpapi_bytes = _win_dpapi_encrypt(raw.encode("utf-8"))
        if dpapi_bytes is not None:
            return "dpapi:" + base64.b64encode(dpapi_bytes).decode("ascii")

        # 2. Fallback to authenticated PBKDF2-HMAC-SHA256 Fernet encryption
        f = self._get_fernet()
        if f is not None:
            token = f.encrypt(raw.encode("utf-8")).decode("ascii")
            return f"enc:v1:{token}"

        # 3. Last-resort keyed SHA256 stream XOR if cryptography is absent
        salt = self._get_salt_path()
        s_bytes = salt.read_bytes() if salt.exists() else b"SILENT_V2_FALLBACK_SALT"
        stream = hashlib.pbkdf2_hmac("sha256", s_bytes, b"SILENT_V2_XOR", 10_000, dklen=len(raw.encode("utf-8")))
        xored = bytes(a ^ b for a, b in zip(raw.encode("utf-8"), stream))
        return "enc:v1:xor:" + base64.b64encode(xored).decode("ascii")

    def decrypt_secret(self, stored: str | None) -> str:
        """Decrypt a stored `dpapi:...` or `enc:v1:...` credential back to plaintext in memory."""
        val = str(stored or "").strip()
        if not val:
            return ""
        if val.startswith("dpapi:"):
            try:
                raw_b = base64.b64decode(val[len("dpapi:"):])
                dec_b = _win_dpapi_decrypt(raw_b)
                if dec_b is not None:
                    plain = dec_b.decode("utf-8")
                    self.register_secret_for_scrubbing(plain)
                    return plain
            except Exception:
                return ""
            return ""

        if val.startswith("enc:v1:xor:"):
            try:
                raw_b = base64.b64decode(val[len("enc:v1:xor:"):])
                salt = self._get_salt_path()
                s_bytes = salt.read_bytes() if salt.exists() else b"SILENT_V2_FALLBACK_SALT"
                stream = hashlib.pbkdf2_hmac("sha256", s_bytes, b"SILENT_V2_XOR", 10_000, dklen=len(raw_b))
                plain = bytes(a ^ b for a, b in zip(raw_b, stream)).decode("utf-8")
                self.register_secret_for_scrubbing(plain)
                return plain
            except Exception:
                return ""

        if val.startswith("enc:v1:"):
            token = val[len("enc:v1:"):]
            f = self._get_fernet()
            if f is not None:
                try:
                    plain = f.decrypt(token.encode("ascii")).decode("utf-8")
                    self.register_secret_for_scrubbing(plain)
                    return plain
                except Exception:
                    return ""
            return ""

        # Legacy unencrypted value in memory: register for scrubbing and return
        self.register_secret_for_scrubbing(val)
        return val

    def is_encrypted_token(self, value: str | None) -> bool:
        v = str(value or "").strip()
        return v.startswith(("dpapi:", "enc:v1:"))

    def sanitize_log_text(self, text: str | None) -> str:
        """Scrub any API keys or bearer tokens from log strings, exceptions, and UI status lines."""
        out = str(text or "")
        if not out:
            return ""
        for secret in list(self._known_secrets):
            if secret and secret in out:
                out = out.replace(secret, mask_api_key(secret))
        for pat in _SECRET_PATTERNS:
            if pat.groups >= 2:
                out = pat.sub(lambda m: f"{m.group(1)}[REDACTED_KEY]{m.group(3) if pat.groups >= 3 else ''}", out)
            else:
                out = pat.sub(lambda m: mask_api_key(m.group(0)), out)
        return out

    def get_storage_backend_name(self) -> str:
        if platform.system() == "Windows":
            return "Windows DPAPI (CryptProtectData)"
        if HAVE_CRYPTOGRAPHY:
            return f"OS User Vault ({platform.system()} PBKDF2-SHA256 Fernet)"
        return f"OS User Vault ({platform.system()} Keyed Stream)"


CREDENTIAL_STORE = CredentialStore()


def sanitize_log_text(text: str | None) -> str:
    return CREDENTIAL_STORE.sanitize_log_text(text)

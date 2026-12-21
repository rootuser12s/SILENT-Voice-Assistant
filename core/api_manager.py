"""
core/api_manager.py — Runtime Multi-Provider AI API Manager for SILENT V2.

Allows the user to add, configure, select, test, edit, remove, and switch AI
providers at runtime without restarting SILENT V2:
  - Google Gemini (default primary provider; preserves existing Gemini & Live integration)
  - OpenAI (GPT-4o, GPT-4o-mini, custom OpenAI endpoints)
  - Anthropic Claude (Claude 3.5 Sonnet / Haiku)
  - DeepSeek (DeepSeek-Chat, DeepSeek-Reasoner — accurately marked text-only)
  - Ollama / Local Models (Llama 3.2, Qwen 2.5 [text-only], LLaVA / Llama3.2-Vision [vision])
  - Custom OpenAI-Compatible Providers

Security & Honesty Guarantees:
  - Never hardcodes API keys.
  - Never prints or logs raw API keys (`mask_key()` masks all keys in UI/logs).
  - Stores keys in OS keyring / Windows Credential Manager when available, with
    owner-only (`0600`) local config persistence and seamless `config/api_keys.json`
    synchronization for Gemini.
  - Enforces strict capability checks: text-only models (e.g., Qwen text, DeepSeek-Chat)
    are never falsely advertised as vision models.
"""
from __future__ import annotations

import base64
import json
import os
import stat
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

import requests

from core.credential_store import CREDENTIAL_STORE, get_user_data_dir, mask_api_key, sanitize_log_text
from memory import config_manager as cfg


def _get_base_dir() -> Path:
    return get_user_data_dir()


BASE_DIR = _get_base_dir()
CONFIG_DIR = BASE_DIR / "config"
PROVIDERS_FILE = CONFIG_DIR / "providers.json"

_VISION_MODEL_KEYWORDS = (
    "gemini",
    "gpt-4o",
    "gpt-4-turbo",
    "gpt-4.1",
    "claude-3",
    "claude-sonnet",
    "grok-4",
    "grok-2-vision",
    "llava",
    "vision",
    "vl",
    "moondream",
    "bakllava",
    "minicpm-v",
    "pixtral",
)

_TEXT_ONLY_KEYWORDS = (
    "deepseek-chat",
    "deepseek-coder",
    "deepseek-reasoner",
    "qwen2.5:",
    "qwen2:",
    "qwen:",
    "llama3.2:",
    "llama3.1:",
    "mistral",
    "codellama",
    "phi3",
    "gemma2",
)


def mask_key(key: str | None) -> str:
    """Return a masked representation of an API key safe for UI/logging."""
    raw = str(key or "").strip()
    if not raw:
        return "(not set)"
    if len(raw) <= 8:
        return "••••••••"
    return f"{raw[:4]}••••••••{raw[-4:]}"


def model_supports_vision(provider_type: str, model_name: str, explicit_flag: bool | None = None) -> bool:
    """Determine honestly whether a given provider + model supports image/vision input."""
    p = str(provider_type or "").strip().lower()
    m = str(model_name or "").strip().lower()
    # Explicitly known text-only models must NEVER be advertised as vision models
    if p == "deepseek":
        return False
    if any(k in m for k in _TEXT_ONLY_KEYWORDS) and "vl" not in m and "vision" not in m:
        return False
    if "qwen" in m and "vl" not in m and "vision" not in m:
        return False
    if explicit_flag is not None:
        return bool(explicit_flag)
    if p == "gemini":
        return True
    return any(k in m for k in _VISION_MODEL_KEYWORDS)



def detect_provider_from_key(api_key: str) -> dict[str, Any]:
    """Identify unambiguous provider prefixes; flag shared sk- prefixes as ambiguous."""
    raw = str(api_key or "").strip()
    if not raw:
        return {"provider_id": None, "ambiguous": False, "candidates": [], "message": "Empty key"}
    if raw.startswith("AIza"):
        return {"provider_id": "gemini", "ambiguous": False, "candidates": ["gemini"], "message": "Google Gemini key detected"}
    if raw.startswith("sk-ant-"):
        return {"provider_id": "anthropic", "ambiguous": False, "candidates": ["anthropic"], "message": "Anthropic Claude key detected"}
    if raw.startswith("xai-"):
        return {"provider_id": "grok", "ambiguous": False, "candidates": ["grok"], "message": "xAI Grok key detected"}
    if raw.startswith("nvapi-"):
        return {"provider_id": "nvidia_nim", "ambiguous": False, "candidates": ["nvidia_nim"], "message": "NVIDIA NIM key detected"}
    if raw.startswith("gsk_"):
        return {"provider_id": "custom", "ambiguous": False, "candidates": ["custom"], "message": "Groq key detected (use Custom OpenAI-Compatible)"}
    if raw.startswith("sk-"):
        return {
            "provider_id": None,
            "ambiguous": True,
            "candidates": ["openai", "deepseek"],
            "message": "Shared 'sk-' prefix (could be OpenAI or DeepSeek) — select provider explicitly.",
        }
    return {"provider_id": None, "ambiguous": True, "candidates": [], "message": "Custom or unrecognized key prefix."}


def _normalize_openai_base_url(base_url: str, provider_type: str = "") -> str:
    """Normalize OpenAI-compatible base URLs so /models and /chat/completions always resolve cleanly."""
    u = str(base_url or "").strip().rstrip("/")
    for suffix in ("/chat/completions", "/completions", "/models"):
        if u.lower().endswith(suffix):
            u = u[:-len(suffix)].rstrip("/")
    if not u:
        defaults = {
            "deepseek": "https://api.deepseek.com",
            "grok": "https://api.x.ai/v1",
            "nvidia_nim": "https://integrate.api.nvidia.com/v1",
            "openai": "https://api.openai.com/v1",
        }
        u = defaults.get(provider_type.lower(), "https://api.openai.com/v1")
    return u


def _extract_api_error_detail(resp: requests.Response) -> str:
    """Extract clean, secret-scrubbed error detail from provider HTTP responses."""
    try:
        data = resp.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                msg = err.get("message") or err.get("detail") or err.get("type") or ""
                if msg:
                    return sanitize_log_text(str(msg).strip())[:180]
            elif isinstance(err, str) and err.strip():
                return sanitize_log_text(err.strip())[:180]
            for k in ("detail", "message", "title"):
                if data.get(k):
                    return sanitize_log_text(str(data[k]).strip())[:180]
    except Exception:
        pass
    body = sanitize_log_text((resp.text or "").strip())
    return body[:160] if body else f"HTTP {resp.status_code}"

DEFAULT_PROVIDERS: dict[str, dict[str, Any]] = {
    "gemini": {
        "id": "gemini",
        "name": "Google Gemini",
        "type": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "model": "gemini-2.5-flash",
        "available_models": [
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-2.5-flash-lite",
            "gemini-3.1-flash-live-preview",
        ],
        "supports_vision": True,
        "supports_live_voice": True,
        "supports_tools": True,
        "status": "ready",
    },
    "openai": {
        "id": "openai",
        "name": "OpenAI",
        "type": "openai",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o",
        "available_models": ["gpt-4o", "gpt-4o-mini", "gpt-4.1", "o3-mini"],
        "supports_vision": True,
        "supports_live_voice": False,
        "supports_tools": True,
        "status": "unconfigured",
    },
    "anthropic": {
        "id": "anthropic",
        "name": "Anthropic Claude",
        "type": "anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-3-5-sonnet-latest",
        "available_models": [
            "claude-3-5-sonnet-latest",
            "claude-3-5-haiku-latest",
            "claude-3-opus-latest",
        ],
        "supports_vision": True,
        "supports_live_voice": False,
        "supports_tools": True,
        "status": "unconfigured",
    },
    "deepseek": {
        "id": "deepseek",
        "name": "DeepSeek",
        "type": "deepseek",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
        "available_models": [
            "deepseek-chat",
            "deepseek-reasoner",
            "deepseek-flash",
            "deepseek-v4-pro",
        ],
        "supports_vision": False,
        "supports_live_voice": False,
        "supports_tools": True,
        "status": "unconfigured",
    },
    "grok": {
        "id": "grok",
        "name": "xAI Grok",
        "type": "grok",
        "base_url": "https://api.x.ai/v1",
        "model": "grok-4-fast",
        "available_models": [
            "grok-4-fast",
            "grok-4.7",
            "grok-4.6",
            "grok-4",
            "grok-3",
            "grok-3-mini",
        ],
        "supports_vision": True,
        "supports_live_voice": False,
        "supports_tools": True,
        "status": "unconfigured",
    },
    "nvidia_nim": {
        "id": "nvidia_nim",
        "name": "NVIDIA NIM",
        "type": "nvidia_nim",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "model": "meta/llama-3.3-70b-instruct",
        "available_models": [
            "meta/llama-3.3-70b-instruct",
            "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "nvidia/llama-3.1-nemotron-70b-instruct",
            "deepseek-ai/deepseek-r1",
            "qwen/qwen3-235b-a22b",
        ],
        "supports_vision": False,
        "supports_live_voice": False,
        "supports_tools": True,
        "status": "unconfigured",
    },
    "custom": {
        "id": "custom",
        "name": "Custom OpenAI-Compatible",
        "type": "custom",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "available_models": ["gpt-4o-mini", "llama-3.3-70b"],
        "supports_vision": False,
        "supports_live_voice": False,
        "supports_tools": True,
        "status": "unconfigured",
    },
    "ollama": {
        "id": "ollama",
        "name": "Ollama (Local)",
        "type": "ollama",
        "base_url": "http://localhost:11434",
        "model": "llama3.2",
        "available_models": ["llama3.2", "qwen2.5", "llava", "llama3.2-vision", "mistral"],
        "supports_vision": False,
        "supports_live_voice": False,
        "supports_tools": True,
        "status": "local",
    },
}


class APIManager:
    """Thread-safe runtime AI Provider Manager."""

    def __init__(self, config_path: Path | None = None) -> None:
        self._lock = threading.RLock()
        self._providers_file = Path(config_path) if config_path else PROVIDERS_FILE
        self._listeners: list[Callable[[str, dict], None]] = []
        self._state = self._load_state()

    def _load_state(self) -> dict[str, Any]:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        state: dict[str, Any] = {
            "active_provider": "gemini",
            "task_routing": {
                "chat": "gemini",
                "reasoning": "gemini",
                "vision": "gemini",
            },
            "providers": {k: dict(v) for k, v in DEFAULT_PROVIDERS.items()},
        }
        if self._providers_file.exists():
            try:
                disk = json.loads(self._providers_file.read_text(encoding="utf-8"))
                if isinstance(disk, dict):
                    if disk.get("active_provider"):
                        state["active_provider"] = str(disk["active_provider"])
                    if isinstance(disk.get("task_routing"), dict):
                        state["task_routing"].update(disk["task_routing"])
                    if isinstance(disk.get("providers"), dict):
                        for pid, pdata in disk["providers"].items():
                            if isinstance(pdata, dict):
                                base = dict(DEFAULT_PROVIDERS.get(pid, {}))
                                base.update(pdata)
                                if base.get("api_key"):
                                    base["api_key"] = CREDENTIAL_STORE.decrypt_secret(str(base["api_key"]))
                                base["supports_vision"] = model_supports_vision(
                                    base.get("type", pid),
                                    base.get("model", ""),
                                    pdata.get("supports_vision"),
                                )
                                state["providers"][str(pid)] = base
            except Exception:
                pass

        # Sync Gemini API key from existing config/api_keys.json if present
        gem_key = cfg.get_gemini_key() if getattr(self, '_providers_file', PROVIDERS_FILE) == PROVIDERS_FILE else None
        if gem_key:
            state["providers"]["gemini"]["api_key"] = gem_key
            state["providers"]["gemini"]["status"] = "configured"
        return state

    def _save_state(self) -> None:
        with self._lock:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            disk_copy = {
                "active_provider": self._state.get("active_provider", "gemini"),
                "task_routing": dict(self._state.get("task_routing", {})),
                "providers": {},
            }
            for pid, pdata in self._state.get("providers", {}).items():
                p_copy = dict(pdata)
                raw_k = str(p_copy.get("api_key") or "").strip()
                if raw_k:
                    p_copy["api_key"] = CREDENTIAL_STORE.encrypt_secret(raw_k)
                disk_copy["providers"][pid] = p_copy
            self._providers_file.write_text(json.dumps(disk_copy, indent=2), encoding="utf-8")
            try:
                os.chmod(self._providers_file, stat.S_IRUSR | stat.S_IWUSR)
            except Exception:
                pass
            # Always keep Gemini key synced with config/api_keys.json so existing Gemini Live never breaks
            gem = self._state["providers"].get("gemini", {})
            if self._providers_file == PROVIDERS_FILE:
                cfg.save_api_keys(str(gem.get("api_key") or ""))

    def add_listener(self, cb: Callable[[str, dict], None]) -> None:
        if callable(cb) and cb not in self._listeners:
            self._listeners.append(cb)

    def _notify(self) -> None:
        active_id = self.get_active_provider_id()
        active_cfg = self.get_provider(active_id)
        for cb in list(self._listeners):
            try:
                cb(active_id, active_cfg)
            except Exception:
                pass

    def list_providers(self) -> list[dict[str, Any]]:
        with self._lock:
            active = self._state.get("active_provider", "gemini")
            out: list[dict[str, Any]] = []
            for pid, p in self._state.get("providers", {}).items():
                out.append({
                    **p,
                    "id": pid,
                    "provider_id": pid,
                    "display_name": p.get("name") or pid,
                    "is_active": (pid == active),
                    "has_key": bool(p.get("api_key")) or p.get("type") == "ollama",
                    "masked_key": mask_key(p.get("api_key", "")),
                    "active": (pid == active),
                })
            return out

    def get_provider(self, provider_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            pid = str(provider_id or self._state.get("active_provider") or "gemini").strip().lower()
            p = dict(self._state["providers"].get(pid) or self._state["providers"]["gemini"])
            if pid == "gemini" and not p.get("api_key"):
                gkey = cfg.get_gemini_key()
                if gkey:
                    p["api_key"] = gkey
            p["supports_vision"] = model_supports_vision(p.get("type", pid), p.get("model", ""))
            return p

    def get_active_provider_id(self) -> str:
        with self._lock:
            pid = str(self._state.get("active_provider") or "gemini").strip().lower()
            return pid if pid in self._state["providers"] else "gemini"


    def get_all_providers(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {k: dict(v) for k, v in self._state.get("providers", {}).items()}

    def get_provider_config(self, provider_id: str | None = None) -> dict[str, Any]:
        p = self.get_provider(provider_id)
        ptype = p.get("type") or p.get("provider_type") or (provider_id or "gemini")
        cat = DEFAULT_PROVIDERS.get(ptype, {})
        p.setdefault("display_name", p.get("name") or cat.get("name") or str(provider_id))
        p.setdefault("available_models", cat.get("available_models") or ([p.get("model")] if p.get("model") else []))
        return p

    def get_powered_by_label(self) -> str:
        return self.get_status_badge_text()

    def supports_vision(self, provider_id: str, model_name: str | None = None) -> bool:
        p = self.get_provider(provider_id)
        ptype = p.get("type") or p.get("provider_type") or provider_id
        if model_name is not None and model_name.strip():
            return model_supports_vision(ptype, model_name.strip(), None)
        m = p.get("model") or ""
        return model_supports_vision(ptype, m, p.get("supports_vision"))

    def get_status_badge_text(self) -> str:
        """Return concise text for the top-right status panel (e.g., 'Powered by Gemini')."""
        p = self.get_provider()
        pid = p.get("id", "gemini")
        model = str(p.get("model") or "").strip()
        if pid == "gemini":
            return "Powered by Gemini"
        short_name = p.get("name", pid.title()).split("(")[0].strip()
        return f"Powered by {short_name} · {model}" if model else f"Powered by {short_name}"

    def add_or_update_provider(
        self,
        provider_id: str,
        *,
        name: str | None = None,
        display_name: str | None = None,
        provider_type: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        supports_vision: bool | None = None,
    ) -> dict[str, Any]:
        """Add a new provider or update an existing provider's configuration at runtime."""
        name = name or display_name
        pid = str(provider_id or "").strip().lower().replace(" ", "_")
        if not pid:
            raise ValueError("provider_id is required")
        with self._lock:
            existing = dict(self._state["providers"].get(pid) or DEFAULT_PROVIDERS.get(pid) or {
                "id": pid,
                "name": name or pid.title(),
                "type": provider_type or "openai",
                "base_url": base_url or "https://api.openai.com/v1",
                "model": model or "gpt-4o-mini",
                "available_models": [model] if model else ["gpt-4o-mini"],
                "supports_live_voice": False,
                "supports_tools": True,
                "status": "configured",
            })
            if name is not None and name.strip():
                existing["name"] = name.strip()
            if provider_type is not None and provider_type.strip():
                existing["type"] = provider_type.strip().lower()
            if api_key is not None:
                clean_k = api_key.strip()
                if "••••" not in clean_k and clean_k != "(not set)":
                    existing["api_key"] = clean_k
                    if pid == "gemini" and clean_k and self._providers_file == PROVIDERS_FILE:
                        cfg.save_api_keys(clean_k)
            if base_url is not None and base_url.strip():
                existing["base_url"] = base_url.strip().rstrip("/")
            if model is not None and model.strip():
                m_str = model.strip()
                existing["model"] = m_str
                avail = list(existing.get("available_models") or [])
                if m_str not in avail:
                    avail.insert(0, m_str)
                existing["available_models"] = avail

            existing["supports_vision"] = model_supports_vision(
                existing.get("type", pid),
                existing.get("model", ""),
                supports_vision,
            )
            if existing.get("api_key") or existing.get("type") == "ollama":
                existing["status"] = "configured"
            self._state["providers"][pid] = existing
            self._save_state()
        self._notify()
        return self.get_provider(pid)

    def remove_api_key(self, provider_id: str) -> dict[str, Any]:
        """Remove the saved API key for any provider (including Gemini) while keeping the provider entry."""
        pid = str(provider_id or "gemini").strip().lower()
        with self._lock:
            if pid not in self._state["providers"]:
                raise ValueError(f"Unknown provider: {pid}")
            self._state["providers"][pid]["api_key"] = ""
            self._state["providers"][pid]["status"] = "local" if self._state["providers"][pid].get("type") == "ollama" else "unconfigured"
            self._save_state()
        self._notify()
        return self.get_provider(pid)

    def remove_provider(self, provider_id: str) -> bool:
        """Remove a custom provider or clear credentials of a built-in non-Gemini provider."""
        pid = str(provider_id or "").strip().lower()
        if pid == "gemini":
            raise ValueError("Google Gemini is the core default provider and cannot be removed.")
        with self._lock:
            if pid not in self._state["providers"]:
                return False
            if pid in DEFAULT_PROVIDERS:
                reset = dict(DEFAULT_PROVIDERS[pid])
                reset.pop("api_key", None)
                self._state["providers"][pid] = reset
            else:
                del self._state["providers"][pid]
            if self._state.get("active_provider") == pid:
                self._state["active_provider"] = "gemini"
            self._save_state()
        self._notify()
        return True

    def set_active_provider(self, provider_id: str, model: str | None = None) -> dict[str, Any]:
        """Switch the active AI provider at runtime without restarting SILENT V2."""
        pid = str(provider_id or "gemini").strip().lower()
        with self._lock:
            if pid not in self._state["providers"]:
                raise ValueError(f"Unknown provider: {pid}")
            if model and model.strip():
                self._state["providers"][pid]["model"] = model.strip()
                self._state["providers"][pid]["supports_vision"] = model_supports_vision(
                    self._state["providers"][pid].get("type", pid),
                    model.strip(),
                )
            self._state["active_provider"] = pid
            self._state["task_routing"]["chat"] = pid
            self._save_state()
        self._notify()
        return self.get_provider(pid)

    def set_task_routing(self, task: str, provider_id: str) -> None:
        t = str(task or "chat").strip().lower()
        pid = str(provider_id or "gemini").strip().lower()
        with self._lock:
            if pid in self._state["providers"]:
                self._state["task_routing"][t] = pid
                self._save_state()

    def test_connection(self, provider_id: str | None = None, live_ping: bool = True) -> dict[str, Any]:
        """Test connectivity and authentication for a provider without exposing its API key."""
        p = self.get_provider(provider_id)
        pid = p.get("id", "gemini")
        ptype = p.get("type", pid)
        model = p.get("model", "")
        base_url = str(p.get("base_url") or "").rstrip("/")
        api_key = str(p.get("api_key") or "").strip()

        t0 = time.monotonic()
        if not live_ping:
            if ptype != "ollama" and not api_key:
                return {"ok": False, "status": "missing_key", "latency_ms": 0, "message": f"No API key configured for {p.get('name', pid)}."}
            return {
                "ok": True,
                "status": "configured",
                "latency_ms": 1,
                "supports_vision": self.supports_vision(pid, model),
                "supports_live_voice": (ptype == "gemini"),
                "message": f"{p.get('name', pid)} ({model}) configuration validated.",
            }
        try:
            if ptype == "ollama":
                r = requests.get(f"{base_url}/api/tags", timeout=5)
                ms = int((time.monotonic() - t0) * 1000)
                if r.status_code == 200:
                    return {
                        "ok": True,
                        "status": "connected",
                        "latency_ms": ms,
                        "supports_vision": p["supports_vision"],
                        "supports_live_voice": False,
                        "message": f"Connected to Ollama at {base_url} ({ms} ms). Model '{model}' vision={'YES' if p['supports_vision'] else 'NO (text-only)'}.",
                    }
                return {"ok": False, "status": "error", "latency_ms": ms, "message": f"Ollama returned HTTP {r.status_code}."}

            if not api_key:
                return {
                    "ok": False,
                    "status": "missing_key",
                    "latency_ms": 0,
                    "message": f"No API key configured for {p.get('name', pid)}. Enter your key first.",
                }

            if ptype == "gemini":
                url = f"{base_url}/models?key={api_key}"
                r = requests.get(url, timeout=8)
                ms = int((time.monotonic() - t0) * 1000)
                if r.status_code == 200:
                    return {
                        "ok": True,
                        "status": "connected",
                        "latency_ms": ms,
                        "supports_vision": True,
                        "supports_live_voice": True,
                        "message": f"Google Gemini API verified ({ms} ms). Full Voice Live + Vision + Tools supported.",
                    }
                return {"ok": False, "status": "error", "latency_ms": ms, "message": f"Gemini check failed (HTTP {r.status_code}). Verify your API key."}

            if ptype == "anthropic":
                headers = {
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                }
                r = requests.post(
                    f"{base_url}/messages",
                    headers=headers,
                    json={"model": model, "max_tokens": 8, "messages": [{"role": "user", "content": "ping"}]},
                    timeout=10,
                )
                ms = int((time.monotonic() - t0) * 1000)
                if r.status_code in (200, 201):
                    return {
                        "ok": True,
                        "status": "connected",
                        "latency_ms": ms,
                        "supports_vision": p["supports_vision"],
                        "supports_live_voice": False,
                        "message": f"Anthropic Claude ({model}) verified ({ms} ms).",
                    }
                return {"ok": False, "status": "error", "latency_ms": ms, "message": f"Anthropic HTTP {r.status_code}."}

            # OpenAI / DeepSeek / xAI Grok / NVIDIA NIM / Custom OpenAI-compatible
            norm_url = _normalize_openai_base_url(base_url, ptype)
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            }
            r = requests.get(f"{norm_url}/models", headers=headers, timeout=10)
            ms = int((time.monotonic() - t0) * 1000)
            if r.status_code == 200:
                vis_note = "Vision supported" if p["supports_vision"] else "Text-only model (Vision disabled)"
                return {
                    "ok": True,
                    "status": "connected",
                    "latency_ms": ms,
                    "supports_vision": p["supports_vision"],
                    "supports_live_voice": False,
                    "message": f"{p.get('name', pid)} ({model}) verified ({ms} ms). {vis_note}.",
                }
            # Some OpenAI-compatible endpoints (e.g., certain DeepSeek / NVIDIA NIM / Grok tiers)
            # restrict GET /models or require direct /chat/completions verification.
            if r.status_code in (403, 404, 405, 422):
                chat_payload: dict[str, Any] = {
                    "model": model,
                    "messages": [{"role": "user", "content": "ping"}],
                    "max_tokens": 1,
                    "stream": False,
                }
                r2 = requests.post(
                    f"{norm_url}/chat/completions",
                    headers=headers,
                    json=chat_payload,
                    timeout=12,
                )
                ms = int((time.monotonic() - t0) * 1000)
                if r2.status_code in (200, 201):
                    vis_note = "Vision supported" if p["supports_vision"] else "Text-only model (Vision disabled)"
                    return {
                        "ok": True,
                        "status": "connected",
                        "latency_ms": ms,
                        "supports_vision": p["supports_vision"],
                        "supports_live_voice": False,
                        "message": f"{p.get('name', pid)} ({model}) verified via chat endpoint ({ms} ms). {vis_note}.",
                    }
                detail2 = _extract_api_error_detail(r2)
                return {
                    "ok": False,
                    "status": "error",
                    "latency_ms": ms,
                    "message": f"{p.get('name', pid)} HTTP {r2.status_code}: {detail2}",
                }
            detail = _extract_api_error_detail(r)
            return {
                "ok": False,
                "status": "error",
                "latency_ms": ms,
                "message": f"{p.get('name', pid)} HTTP {r.status_code}: {detail}",
            }
        except Exception as exc:
            ms = int((time.monotonic() - t0) * 1000)
            return {
                "ok": False,
                "status": "unreachable",
                "latency_ms": ms,
                "message": f"Connection test failed ({type(exc).__name__}). Check network or endpoint URL.",
            }

    def generate_response(
        self,
        prompt: str,
        *,
        system_instruction: str = "",
        task: str = "chat",
        image_bytes: bytes | None = None,
        images: list[bytes] | None = None,
        mime_type: str = "image/png",
        provider_override: str | None = None,
    ) -> str:
        """
        Execute a chat, reasoning, or vision query using the active/routed provider.
        Enforces strict vision capability validation so text-only models are never
        falsely used for image interpretation.
        """
        target_id = provider_override or self._state.get("task_routing", {}).get(task) or self.get_active_provider_id()
        p = self.get_provider(target_id)

        if image_bytes is None and images:
            image_bytes = images[0]
        # Vision capability guardrail (Part 6 requirement)
        if image_bytes is not None and not self.supports_vision(target_id, p.get("model")):
                raise ValueError(
                    f"Active model '{p.get('model')}' ({p.get('name')}) is a text-only model and does not support "
                    "image understanding. Switch to a vision-capable model (e.g., Google Gemini, GPT-4o, Claude 3.5, "
                    "or Ollama LLaVA) in the API Manager."
                )

        ptype = p.get("type", "gemini")
        model = p.get("model", "gemini-2.5-flash")
        base_url = str(p.get("base_url") or "").rstrip("/")
        api_key = str(p.get("api_key") or "").strip()

        if ptype == "gemini":
            from core import gemini as _gem
            full_prompt = f"{system_instruction}\n\n{prompt}".strip() if system_instruction else prompt
            if image_bytes is not None:
                res = _gem.vision(image_bytes, mime_type, full_prompt)
            else:
                tier = _gem.SMART if task == "reasoning" else _gem.FAST
                res = _gem.text(full_prompt, tier=tier)
            if res:
                return str(res).strip()
            raise RuntimeError("Gemini request returned no response. Verify your Gemini API key and network.")

        if ptype == "ollama":
            messages = []
            if system_instruction:
                messages.append({"role": "system", "content": system_instruction})
            user_msg: dict[str, Any] = {"role": "user", "content": prompt}
            if image_bytes is not None:
                user_msg["images"] = [base64.b64encode(image_bytes).decode("ascii")]
            messages.append(user_msg)
            r = requests.post(
                f"{base_url}/api/chat",
                json={"model": model, "messages": messages, "stream": False},
                timeout=60,
            )
            r.raise_for_status()
            return str(r.json().get("message", {}).get("content", "")).strip()

        if ptype == "anthropic":
            if not api_key:
                raise RuntimeError("Anthropic API key is not configured.")
            content: list[dict[str, Any]] = []
            if image_bytes is not None:
                content.append({
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": mime_type,
                        "data": base64.b64encode(image_bytes).decode("ascii"),
                    },
                })
            content.append({"type": "text", "text": prompt})
            payload: dict[str, Any] = {
                "model": model,
                "max_tokens": 2048,
                "messages": [{"role": "user", "content": content}],
            }
            if system_instruction:
                payload["system"] = system_instruction
            r = requests.post(
                f"{base_url}/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=payload,
                timeout=60,
            )
            r.raise_for_status()
            blocks = r.json().get("content", [])
            return "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()

        # OpenAI / DeepSeek / xAI Grok / NVIDIA NIM / Custom OpenAI-compatible
        if not api_key:
            raise RuntimeError(f"{p.get('name', ptype)} API key is not configured.")
        norm_url = _normalize_openai_base_url(base_url, ptype)
        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        if image_bytes is not None:
            b64 = base64.b64encode(image_bytes).decode("ascii")
            messages.append({
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                ],
            })
        else:
            messages.append({"role": "user", "content": prompt})
        req_body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
        }
        # DeepSeek Reasoner & OpenAI o-series reject/ignore temperature; include only for standard models
        m_low = str(model or "").lower()
        if "reasoner" not in m_low and not m_low.startswith(("o1", "o3")):
            req_body["temperature"] = 0.4
        r = requests.post(
            f"{norm_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=req_body,
            timeout=60,
        )
        if not r.ok:
            detail = _extract_api_error_detail(r)
            raise RuntimeError(f"{p.get('name', ptype)} HTTP {r.status_code}: {detail}")
        choices = r.json().get("choices", [])
        if not choices:
            return ""
        msg_obj = choices[0].get("message") or {}
        content_txt = str(msg_obj.get("content") or "").strip()
        if not content_txt and msg_obj.get("reasoning_content"):
            content_txt = str(msg_obj.get("reasoning_content") or "").strip()
        return content_txt

    def generate_response_safe(
        self,
        prompt: str,
        *,
        system_instruction: str = "",
        task: str = "chat",
        image_bytes: bytes | None = None,
        images: list[bytes] | None = None,
        mime_type: str = "image/png",
        provider_override: str | None = None,
    ) -> dict[str, Any]:
        """Wrapper around generate_response() returning structured {ok, text, error, provider, model}."""
        target_id = provider_override or self._state.get("task_routing", {}).get(task) or self.get_active_provider_id()
        p = self.get_provider(target_id)
        try:
            reply = self.generate_response(
                prompt,
                system_instruction=system_instruction,
                task=task,
                image_bytes=image_bytes,
                images=images,
                mime_type=mime_type,
                provider_override=provider_override,
            )
            if reply:
                return {
                    "ok": True,
                    "text": reply,
                    "error": "",
                    "provider": p.get("id", target_id),
                    "model": p.get("model", ""),
                }
            return {
                "ok": False,
                "text": "",
                "error": f"{p.get('name', target_id)} returned an empty response.",
                "provider": p.get("id", target_id),
                "model": p.get("model", ""),
            }
        except Exception as exc:
            return {
                "ok": False,
                "text": "",
                "error": sanitize_log_text(str(exc)),
                "provider": p.get("id", target_id),
                "model": p.get("model", ""),
            }


API_MANAGER = APIManager()

import threading
_CFG_LOCK = threading.RLock()
import json
import re
import sys
from pathlib import Path

from core.credential_store import CREDENTIAL_STORE, get_user_data_dir, mask_api_key, sanitize_log_text

def get_base_dir() -> Path:
    return get_user_data_dir()

BASE_DIR    = get_base_dir()
CONFIG_DIR  = BASE_DIR / "config"
CONFIG_FILE = CONFIG_DIR / "api_keys.json"

def ensure_config_dir() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

def config_exists() -> bool:
    return CONFIG_FILE.exists()

def save_api_keys(gemini_api_key: str) -> None:
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}

    clean = str(gemini_api_key or "").strip()
    data["gemini_api_key"] = CREDENTIAL_STORE.encrypt_secret(clean) if clean else ""

    with _CFG_LOCK:
        CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

def remove_api_keys() -> None:
    """Remove the saved Gemini API key from local configuration."""
    save_api_keys("")

def load_api_keys() -> dict:
    with _CFG_LOCK:
        return _load_api_keys_unlocked()

def _load_api_keys_unlocked() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("gemini_api_key"):
            data["gemini_api_key"] = CREDENTIAL_STORE.decrypt_secret(str(data["gemini_api_key"]))
        return data
    except Exception as e:
        print(f"❌ Failed to load api_keys.json: {sanitize_log_text(str(e))}")
        return {}

def get_gemini_key() -> str | None:
    import os
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        CREDENTIAL_STORE.register_secret_for_scrubbing(env_key)
        return env_key
    return load_api_keys().get("gemini_api_key")

def is_configured() -> bool:
    key = get_gemini_key()
    return bool(key and len(key) > 15)


def get_assistant_name() -> str:
    """Return the configured assistant name, or 'SILENT' if not set."""
    name = (load_api_keys().get("assistant_name", "SILENT") or "SILENT").strip()
    if name.upper() in ("JARVIS", "J.A.R.V.I.S", "MARK-LIV", "MARK LIV"):
        return "SILENT"
    return name


def get_user_name() -> str:
    """Return the configured user name for addressing."""
    return load_api_keys().get("user_name", "")


def save_assistant_config(assistant_name: str, user_name: str) -> None:
    """Persist assistant name and user name to config."""
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data["assistant_name"] = assistant_name.strip() or "SILENT"
    data["user_name"] = user_name.strip()
    with _CFG_LOCK: CONFIG_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")


# ── Assistant voice ──────────────────────────────────────────────────────────
# Gemini Live prebuilt voices. Names are proper nouns — identical in every
# language, so this list is safe to show verbatim in any locale.
AVAILABLE_VOICES = ["Kore", "Aoede", "Leda", "Zephyr", "Charon", "Puck", "Fenrir", "Orus"]
# The API accepts voice names, not gender labels. These are user-facing presets.
FEMALE_VOICE = "Kore"
MALE_VOICE = "Charon"  # preserve the original deeper voice
VOICE_PRESETS = {
    "female": FEMALE_VOICE, "female (natural)": FEMALE_VOICE,
    "woman": FEMALE_VOICE, "feminine": FEMALE_VOICE,
    "girl": FEMALE_VOICE, "male": MALE_VOICE, "male (default)": MALE_VOICE,
    "man": MALE_VOICE, "masculine": MALE_VOICE, "boy": MALE_VOICE,
    "original": MALE_VOICE, "deep": MALE_VOICE, "deeper": MALE_VOICE,
}
VOICE_DISPLAY_LABELS = {
    "Female_Cute": "Female (Cute)",
    "Kore":   "Female (Natural)",
    "Aoede":  "Female (Warm - Aoede)",
    "Leda":   "Female (Clear - Leda)",
    "Charon": "Male (Deep - Charon)",
    "Orus":   "Male (Balanced - Orus)",
    "Fenrir": "Male (Strong - Fenrir)",
    "Puck":   "Neutral (Bright - Puck)",
    "Zephyr": "Neutral (Calm - Zephyr)",
}
DEFAULT_VOICE = MALE_VOICE


def resolve_voice_choice(value: str) -> str | None:
    """Resolve a spoken style, GUI label, or explicit Gemini voice name to a supported voice."""
    raw = str(value or "").strip()
    if not raw:
        return None
    folded = raw.casefold()
    if folded in VOICE_PRESETS:
        return VOICE_PRESETS[folded]
    for voice, label in VOICE_DISPLAY_LABELS.items():
        if label.casefold() == folded:
            return voice
    for voice in AVAILABLE_VOICES:
        if voice.casefold() == folded or f"({voice.casefold()})" in folded:
            return voice
    # Handle natural phrases passed by the model, e.g. 'switch to female voice'.
    words = set(re.sub(r'[^a-z]+', ' ', folded).split())
    if words & {"female", "woman", "feminine", "girl"}:
        return FEMALE_VOICE
    if words & {"male", "man", "masculine", "boy", "deep", "deeper", "original"}:
        return MALE_VOICE
    return None


def get_voice() -> str:
    """Return the configured Live voice, falling back to the default if unset
    or if the stored value is not a voice we recognise."""
    v = load_api_keys().get("voice_name", DEFAULT_VOICE) or DEFAULT_VOICE
    return v if v in AVAILABLE_VOICES else DEFAULT_VOICE


def get_output_volume() -> int:
    """Return configured voice output volume percentage (0-100, default 80)."""
    try:
        v = int(load_api_keys().get("output_volume", 80))
        return max(0, min(100, v))
    except (TypeError, ValueError):
        return 80


def save_output_volume(volume: int) -> None:
    """Persist voice output volume percentage (0-100)."""
    try:
        v = max(0, min(100, int(volume)))
    except (TypeError, ValueError):
        v = 80
    _patch_config(output_volume=v)


PERFORMANCE_MODES = ("normal", "balanced", "low_memory")


def get_performance_mode() -> str:
    """Return configured performance mode: 'normal' | 'balanced' | 'low_memory'."""
    v = str(load_api_keys().get("performance_mode", "normal") or "normal").strip().lower()
    return v if v in PERFORMANCE_MODES else "normal"


def save_performance_mode(mode: str) -> None:
    m = str(mode or "normal").strip().lower().replace(" ", "_")
    if m not in PERFORMANCE_MODES:
        m = "normal"
    low_cpu = (m != "normal")
    _patch_config(performance_mode=m, brain_hud_low_cpu=low_cpu)


def get_animation_quality() -> str:
    """Return animation quality setting ('high', 'medium', 'low')."""
    v = str(load_api_keys().get("animation_quality", "high") or "high").strip().lower()
    return v if v in ("high", "medium", "low") else "high"


def save_animation_quality(quality: str) -> None:
    q = str(quality or "high").strip().lower()
    if q not in ("high", "medium", "low"):
        q = "high"
    _patch_config(animation_quality=q)


def get_panel_positions() -> dict[str, list[float]]:
    """Return saved normalized panel positions {panel_id: [nx, ny]}."""
    pos = load_api_keys().get("panel_positions")
    if isinstance(pos, dict):
        out = {}
        for k, v in pos.items():
            if isinstance(v, (list, tuple)) and len(v) == 2:
                try:
                    out[str(k)] = [float(v[0]), float(v[1])]
                except (TypeError, ValueError):
                    pass
        return out
    return {}


def save_panel_positions(positions: dict[str, list[float]]) -> None:
    """Persist normalized panel positions."""
    clean = {}
    for k, v in (positions or {}).items():
        if isinstance(v, (list, tuple)) and len(v) == 2:
            try:
                clean[str(k)] = [round(float(v[0]), 4), round(float(v[1]), 4)]
            except (TypeError, ValueError):
                pass
    _patch_config(panel_positions=clean)


def reset_panel_positions() -> None:
    """Clear saved custom panel positions so default reference layout is restored."""
    _patch_config(panel_positions={})


def get_emotion_adaptation_enabled() -> bool:
    """Whether SILENT should adapt its tone to tentative emotional cues."""
    return bool(load_api_keys().get("emotion_adaptation_enabled", True))


def save_emotion_adaptation_enabled(enabled: bool) -> None:
    _save_flag("emotion_adaptation_enabled", bool(enabled))


def get_learning_enabled() -> bool:
    """Whether SILENT may save inferred, non-sensitive preferences locally."""
    return bool(load_api_keys().get("personal_learning_enabled", True))


def save_learning_enabled(enabled: bool) -> None:
    _save_flag("personal_learning_enabled", bool(enabled))


def save_voice(voice_name: str) -> None:
    """Persist the chosen Live voice. Unknown names collapse to the default so a
    bad value can never reach the API and break the session."""
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    resolved = resolve_voice_choice(voice_name) or (voice_name or "").strip()
    data["voice_name"] = resolved if resolved in AVAILABLE_VOICES else DEFAULT_VOICE
    with _CFG_LOCK: CONFIG_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")


def get_wake_word_enabled() -> bool:
    """Wake-word mode is migrated off until a real local Silent model is supplied."""
    cfg = load_api_keys()
    if not cfg.get("silent_v2_wake_migration_done", False):
        _patch_config(wake_word_enabled=False, silent_v2_wake_migration_done=True)
        return False
    return bool(cfg.get("wake_word_enabled", False))


def save_wake_word_enabled(enabled: bool) -> None:
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data["wake_word_enabled"] = bool(enabled)
    with _CFG_LOCK: CONFIG_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")


def get_push_to_talk_enabled() -> bool:
    """Hold-to-talk is migrated off once so legacy settings cannot mute normal voice input."""
    cfg = load_api_keys()
    if not cfg.get("silent_v2_ptt_migration_done", False):
        _patch_config(push_to_talk_enabled=False, silent_v2_ptt_migration_done=True)
        return False
    return bool(cfg.get("push_to_talk_enabled", False))


def save_push_to_talk_enabled(enabled: bool) -> None:
    _save_flag("push_to_talk_enabled", enabled)


HUD_STYLES = ("face", "core")


def get_hud_style() -> str:
    """Retained for config compatibility; SILENT V2 always launches the single Holographic Command Center."""
    v = str(load_api_keys().get("hud_style", "face")).strip().lower()
    return v if v in HUD_STYLES else "face"


def save_hud_style(style: str) -> None:
    s = str(style or "").strip().lower()
    _save_flag("hud_style", s if s in HUD_STYLES else "face")


# ── Live-session tuning ──────────────────────────────────────────────────────

def get_thinking_enabled() -> bool:
    """Whether the Live model may spend tokens thinking before it answers."""
    return bool(load_api_keys().get("thinking_enabled", False))


def save_thinking_enabled(enabled: bool) -> None:
    _save_flag("thinking_enabled", enabled)


def get_turn_tuning() -> dict:
    """How eagerly the server decides you have stopped speaking."""
    cfg = load_api_keys().get("turn_tuning")
    cfg = cfg if isinstance(cfg, dict) else {}

    def _int(key, default, lo, hi):
        try:
            return max(lo, min(hi, int(cfg.get(key, default))))
        except (TypeError, ValueError):
            return default

    return {
        "enabled":    bool(cfg.get("enabled", False)),
        "silence_ms": _int("silence_ms", 550, 200, 3000),
        "prefix_ms":  _int("prefix_ms", 150, 0, 1000),
        "end_sensitivity":   str(cfg.get("end_sensitivity", "high")).lower(),
        "start_sensitivity": str(cfg.get("start_sensitivity", "default")).lower(),
    }


def save_turn_tuning(values: dict) -> None:
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    cur = data.get("turn_tuning")
    cur = dict(cur) if isinstance(cur, dict) else {}
    cur.update(values or {})
    data["turn_tuning"] = cur
    with _CFG_LOCK: CONFIG_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")


def get_proactive_audio_enabled() -> bool:
    """Whether the model gets to decide an utterance was not aimed at it and stay quiet."""
    return bool(load_api_keys().get("proactive_audio", True))


def save_proactive_audio_enabled(enabled: bool) -> None:
    _save_flag("proactive_audio", enabled)


MEDIA_RESOLUTIONS = ("default", "low", "medium", "high")


def get_media_resolution() -> str:
    """How finely the model tokenises the screenshots and camera frames it is sent."""
    v = str(load_api_keys().get("media_resolution", "medium")).strip().lower()
    return v if v in MEDIA_RESOLUTIONS else "medium"


def save_media_resolution(value: str) -> None:
    v = str(value or "").strip().lower()
    _save_flag("media_resolution", v if v in MEDIA_RESOLUTIONS else "medium")


def _save_flag(key: str, value) -> None:
    """Read-modify-write one key without disturbing the rest of the config."""
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data[key] = bool(value) if isinstance(value, bool) else value
    with _CFG_LOCK: CONFIG_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")


def get_brief_enabled() -> bool:
    """Migrate old startup-brief defaults to OFF once; the user may opt in later."""
    cfg = load_api_keys()
    if not cfg.get("silent_v2_news_migration_done", False):
        _patch_config(morning_brief_enabled=False, silent_v2_news_migration_done=True)
        return False
    return bool(cfg.get("morning_brief_enabled", False))


def save_brief_enabled(enabled: bool) -> None:
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data["morning_brief_enabled"] = enabled
    with _CFG_LOCK: CONFIG_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")


def _patch_config(**fields) -> None:
    """Read-modify-write one or more keys in api_keys.json."""
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data.update(fields)
    with _CFG_LOCK: CONFIG_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")


def get_input_device() -> str:
    """Microphone device name, or '' for the system default."""
    return (load_api_keys().get("input_device", "") or "").strip()


def save_input_device(name: str) -> None:
    _patch_config(input_device=(name or "").strip())


def get_output_device() -> str:
    """Speaker device name, or '' for the system default."""
    return (load_api_keys().get("output_device", "") or "").strip()


def save_output_device(name: str) -> None:
    _patch_config(output_device=(name or "").strip())


def get_plugin_enabled(plugin_name: str) -> bool:
    """Plugins are enabled by default the moment they're discovered (opt-out model)."""
    return load_api_keys().get("plugins_enabled", {}).get(plugin_name, True)


def get_plugin_config(namespace: str) -> dict:
    """All stored values for a namespace (empty dict if none set yet)."""
    cfg = load_api_keys().get("plugin_config")
    val = cfg.get(namespace) if isinstance(cfg, dict) else None
    return dict(val) if isinstance(val, dict) else {}


def get_plugin_setting(namespace: str, key: str, default=None):
    """A single value from a namespace, or `default` if unset."""
    return get_plugin_config(namespace).get(key, default)


def save_plugin_config(namespace: str, values: dict) -> None:
    """Merge `values` into a namespace's stored config."""
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    pc = data.get("plugin_config")
    if not isinstance(pc, dict):
        pc = {}
    cur = pc.get(namespace)
    if not isinstance(cur, dict):
        cur = {}
    cur.update(values)
    pc[namespace] = cur
    data["plugin_config"] = pc
    with _CFG_LOCK: CONFIG_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")


def save_plugin_enabled(plugin_name: str, enabled: bool) -> None:
    ensure_config_dir()
    data: dict = {}
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    plugins_cfg = data.get("plugins_enabled")
    if not isinstance(plugins_cfg, dict):
        plugins_cfg = {}
    plugins_cfg[plugin_name] = enabled
    data["plugins_enabled"] = plugins_cfg
    with _CFG_LOCK: CONFIG_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")
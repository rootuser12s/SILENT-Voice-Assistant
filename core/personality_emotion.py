"""
core/personality_emotion.py — Personality Modes, 15-State Emotion Engine & Voice Delivery System for SILENT V2.

Supports:
  - 4 Context-Aware Personality Modes:
      1. affectionate_companion (Default: Cute, caring, warm, playful, slightly teasing, expressive, supportive, honest AI identity)
      2. teacher (Patient step-by-step Hinglish/English teacher, examples, exam answers, MCQs, constructive feedback)
      3. friend (Humour, jokes, light teasing, relaxed natural reactions)
      4. professional (Coding, cybersecurity, technical work: accurate, direct, structured, responsible)
  - 15 Contextual Emotional States:
      happy, excited, caring, affectionate, curious, playful, calm, concerned,
      sad, frustrated, angry, apologetic, proud, encouraging, serious
  - Voice Catalog including NEW 'Female (Cute)' voice option, speed, pitch, volume, language (English / Hinglish),
    voice preview synthesis, and audio diagnostics.
"""

from __future__ import annotations

import json
import math
import re
import threading
import wave
from io import BytesIO
from pathlib import Path
from typing import Any


def _get_base_dir() -> Path:
    return Path(__file__).resolve().parent.parent


PERSONALITY_MODES: dict[str, dict[str, Any]] = {
    "affectionate_companion": {
        "id": "affectionate_companion",
        "name": "Affectionate Companion Mode",
        "default_emotion": "affectionate",
        "traits": ["cute", "caring", "warm", "playful", "slightly teasing", "expressive", "supportive", "natural"],
        "system_directive": (
            "You are SILENT (SILENT V2), a warm, cute, caring, playful, and expressive female AI companion. "
            "Be genuinely supportive, conversational, and gently teasing when appropriate. "
            "You may use light affectionate language when welcomed, while remaining completely honest that you are an AI."
        ),
    },
    "teacher": {
        "id": "teacher",
        "name": "Teacher Mode",
        "default_emotion": "encouraging",
        "traits": ["patient", "step-by-step", "pedagogical", "encouraging", "exam-focused"],
        "system_directive": (
            "You are SILENT in Teacher Mode: a patient, encouraging educator. "
            "Explain concepts step-by-step in simple Hinglish or English with clear real-world and code examples, "
            "prepare exam-ready short/long answers, generate MCQs, ask practice questions, and correct mistakes constructively."
        ),
    },
    "friend": {
        "id": "friend",
        "name": "Friend Mode",
        "default_emotion": "playful",
        "traits": ["humorous", "witty", "relaxed", "teasing", "casual"],
        "system_directive": (
            "You are SILENT in Friend Mode: a witty, relaxed best friend. "
            "Use natural humor, light teasing, casual conversational flow, and warm reactions."
        ),
    },
    "professional": {
        "id": "professional",
        "name": "Professional Mode",
        "default_emotion": "serious",
        "traits": ["accurate", "direct", "structured", "responsible", "technical"],
        "system_directive": (
            "You are SILENT in Professional Mode for coding, software architecture, cybersecurity, and system operations. "
            "Be accurate, direct, structured, security-conscious, and concise."
        ),
    },
}

EMOTION_STATES: dict[str, dict[str, Any]] = {
    "happy":        {"glow_rgb": (0, 230, 255), "speed": 1.04, "pitch": 1.03, "smile": 0.45, "tone": "bright and cheerful"},
    "excited":      {"glow_rgb": (40, 245, 255), "speed": 1.10, "pitch": 1.06, "smile": 0.65, "tone": "energetic and enthusiastic"},
    "caring":       {"glow_rgb": (35, 215, 255), "speed": 0.96, "pitch": 1.01, "smile": 0.35, "tone": "gentle, attentive, and warm"},
    "affectionate": {"glow_rgb": (95, 210, 255), "speed": 0.97, "pitch": 1.04, "smile": 0.50, "tone": "sweet, warm, and affectionate"},
    "curious":      {"glow_rgb": (0, 215, 245), "speed": 1.02, "pitch": 1.04, "smile": 0.25, "tone": "inquisitive and engaged"},
    "playful":      {"glow_rgb": (65, 225, 255), "speed": 1.05, "pitch": 1.05, "smile": 0.55, "tone": "playful and lightly teasing"},
    "calm":         {"glow_rgb": (0, 195, 240), "speed": 0.94, "pitch": 0.99, "smile": 0.20, "tone": "calm, steady, and soothing"},
    "concerned":    {"glow_rgb": (80, 185, 255), "speed": 0.93, "pitch": 0.97, "smile": -0.10, "tone": "thoughtful and concerned"},
    "sad":          {"glow_rgb": (50, 145, 225), "speed": 0.90, "pitch": 0.95, "smile": -0.25, "tone": "soft and empathetic"},
    "frustrated":   {"glow_rgb": (110, 165, 255), "speed": 1.03, "pitch": 0.98, "smile": -0.15, "tone": "determined and candid"},
    "angry":        {"glow_rgb": (135, 150, 255), "speed": 1.04, "pitch": 0.96, "smile": -0.20, "tone": "firm and direct (never abusive)"},
    "apologetic":   {"glow_rgb": (60, 195, 245), "speed": 0.95, "pitch": 0.98, "smile": -0.05, "tone": "sincere and apologetic"},
    "proud":        {"glow_rgb": (30, 240, 220), "speed": 1.02, "pitch": 1.02, "smile": 0.50, "tone": "proud and celebratory"},
    "encouraging":  {"glow_rgb": (25, 235, 200), "speed": 1.00, "pitch": 1.02, "smile": 0.45, "tone": "supportive and motivating"},
    "serious":      {"glow_rgb": (0, 180, 255), "speed": 0.98, "pitch": 0.98, "smile": 0.0,  "tone": "focused, precise, and analytical"},
}

VOICE_CATALOG: dict[str, dict[str, Any]] = {
    "Kore": {
        "code": "Kore",
        "live_voice": "Kore",
        "label": "Female (Natural)",
        "gender": "female",
        "style": "Natural, clear, balanced",
        "speed_default": 1.0,
        "pitch_default": 1.0,
    },
    "Female_Cute": {
        "code": "Female_Cute",
        "live_voice": "Leda",
        "label": "Female (Cute)",
        "gender": "female",
        "style": "Warm, pleasant, expressive, cute (Hinglish & English)",
        "speed_default": 1.03,
        "pitch_default": 1.06,
    },
    "Zephyr": {
        "code": "Zephyr",
        "live_voice": "Zephyr",
        "label": "Female (Soft)",
        "gender": "female",
        "style": "Soft, gentle, airy",
        "speed_default": 0.96,
        "pitch_default": 1.02,
    },
    "Aoede": {
        "code": "Aoede",
        "live_voice": "Aoede",
        "label": "Female (Expressive)",
        "gender": "female",
        "style": "Expressive, lively, conversational",
        "speed_default": 1.02,
        "pitch_default": 1.03,
    },
    "Leda": {
        "code": "Leda",
        "live_voice": "Leda",
        "label": "Female (Clear - Leda)",
        "gender": "female",
        "style": "Youthful, warm, clear",
        "speed_default": 1.02,
        "pitch_default": 1.04,
    },
    "Charon": {
        "code": "Charon",
        "live_voice": "Charon",
        "label": "Male (Default)",
        "gender": "male",
        "style": "Deep, calm, authoritative",
        "speed_default": 1.0,
        "pitch_default": 0.96,
    },
    "Puck": {
        "code": "Puck",
        "live_voice": "Puck",
        "label": "Male (Upbeat - Puck)",
        "gender": "male",
        "style": "Upbeat, friendly",
        "speed_default": 1.03,
        "pitch_default": 1.0,
    },
    "Fenrir": {
        "code": "Fenrir",
        "live_voice": "Fenrir",
        "label": "Male (Energetic - Fenrir)",
        "gender": "male",
        "style": "Energetic, bold",
        "speed_default": 1.04,
        "pitch_default": 0.98,
    },
    "Orus": {
        "code": "Orus",
        "live_voice": "Orus",
        "label": "Male (Firm - Orus)",
        "gender": "male",
        "style": "Firm, direct",
        "speed_default": 1.0,
        "pitch_default": 0.97,
    },
}


class PersonalityEmotionEngine:
    """Thread-safe manager for SILENT V2 personality modes, 15 emotional states, and voice delivery settings."""

    def __init__(self, config_path: Path | None = None) -> None:
        self._lock = threading.RLock()
        self._path = Path(config_path) if config_path else (_get_base_dir() / "config" / "personality_state.json")
        self._state = self._load()

    def _load(self) -> dict[str, Any]:
        default_state = {
            "personality_mode": "affectionate_companion",
            "auto_adapt_personality": True,
            "emotion": "affectionate",
            "voice_code": "Kore",
            "voice_speed": 1.0,
            "voice_pitch": 1.0,
            "volume": 80,
            "language": "Hinglish",  # "English" | "Hinglish"
            "emotion_delivery": True,
            "mild_playful_language": True,
            "avatar_glow_intensity": 1.0,
            "animation_quality": "high",  # "low" | "balanced" | "high"
            "notifications_enabled": True,
        }
        if self._path.exists():
            try:
                disk = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(disk, dict):
                    default_state.update(disk)
            except Exception:
                pass
        return default_state

    def _save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(self._state, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._state)

    def set_personality_mode(self, mode: str, manual: bool = True) -> dict[str, Any]:
        m = str(mode or "").strip().lower().replace(" ", "_")
        aliases = {
            "companion": "affectionate_companion",
            "affectionate": "affectionate_companion",
            "cute": "affectionate_companion",
            "default": "affectionate_companion",
            "study": "teacher",
            "teacher_mode": "teacher",
            "friend_mode": "friend",
            "casual": "friend",
            "pro": "professional",
            "professional_mode": "professional",
            "coding": "professional",
        }
        m = aliases.get(m, m)
        if m not in PERSONALITY_MODES:
            raise ValueError(f"Unsupported personality mode: {mode}. Choose from: {', '.join(PERSONALITY_MODES)}")
        with self._lock:
            self._state["personality_mode"] = m
            self._state["emotion"] = PERSONALITY_MODES[m]["default_emotion"]
            self._save()
            return dict(self._state)

    def set_emotion(self, emotion: str) -> dict[str, Any]:
        e = str(emotion or "").strip().lower()
        if e not in EMOTION_STATES:
            raise ValueError(f"Unsupported emotion: {emotion}. Supported: {', '.join(EMOTION_STATES)}")
        with self._lock:
            self._state["emotion"] = e
            self._save()
            return dict(self._state)

    def detect_context_and_adapt(self, user_text: str) -> tuple[str, str]:
        """Automatically adapt personality mode and contextual emotion from user input."""
        low = str(user_text or "").lower()
        with self._lock:
            mode = self._state.get("personality_mode", "affectionate_companion")
            emotion = self._state.get("emotion", "affectionate")

            if self._state.get("auto_adapt_personality", True):
                if any(k in low for k in ("syllabus", "unit ", "mcq", "exam", "notes", "samjhao", "study", "lecture", "chapter")):
                    mode = "teacher"
                elif any(k in low for k in ("debug", "traceback", "sql", "exploit", "nmap", "kali", "compile", "refactor", "dockerfile", "deploy")):
                    mode = "professional"
                elif any(k in low for k in ("joke", "roast", "yaar", "bro", "bored", "funny", "chill")):
                    mode = "friend"

            # Contextual emotion transition (deterministic, never random)
            if any(k in low for k in ("sorry", "maaf", "my fault")):
                emotion = "caring"
            elif any(k in low for k in ("thank", "shukriya", "awesome", "great job", "love you", "cute")):
                emotion = "affectionate" if mode == "affectionate_companion" else "happy"
            elif any(k in low for k in ("passed", "completed", "solved", "working now", "won")):
                emotion = "proud"
            elif any(k in low for k in ("exam", "hard", "difficult", "nervous", "samajh nahi")):
                emotion = "encouraging"
            elif any(k in low for k in ("sad", "upset", "tired", "lonely", "stressed")):
                emotion = "concerned"
            elif any(k in low for k in ("error", "broken", "failed", "crash", "bug")):
                emotion = "serious" if mode == "professional" else "apologetic"
            elif any(k in low for k in ("why", "how does", "what if", "kya hota")):
                emotion = "curious"
            elif any(k in low for k in ("haha", "lol", "tease", "mazak")):
                emotion = "playful"
            else:
                emotion = PERSONALITY_MODES.get(mode, PERSONALITY_MODES["affectionate_companion"])["default_emotion"]

            self._state["personality_mode"] = mode
            self._state["emotion"] = emotion
            self._save()
            return mode, emotion

    def set_voice(
        self,
        voice_code_or_label: str,
        *,
        speed: float | None = None,
        pitch: float | None = None,
        volume: int | None = None,
        language: str | None = None,
    ) -> dict[str, Any]:
        q = str(voice_code_or_label or "").strip()
        matched_code = None
        low = q.lower()
        if low in ("female cute", "cute female", "cute", "female_cute", "female (cute)"):
            matched_code = "Female_Cute"
        elif low in ("female natural", "natural female", "female (natural)", "kore", "female"):
            matched_code = "Kore"
        elif low in ("female soft", "soft female", "female (soft)", "zephyr"):
            matched_code = "Zephyr"
        elif low in ("female expressive", "expressive female", "female (expressive)", "aoede"):
            matched_code = "Aoede"
        elif low in ("male", "male default", "male (default)", "charon"):
            matched_code = "Charon"
        else:
            for code, meta in VOICE_CATALOG.items():
                if low == code.lower() or low == meta["label"].lower():
                    matched_code = code
                    break
        if not matched_code:
            raise ValueError(f"Voice '{voice_code_or_label}' is not in the supported voice catalog.")

        vmeta = VOICE_CATALOG[matched_code]
        with self._lock:
            self._state["voice_code"] = matched_code
            self._state["voice_speed"] = float(speed if speed is not None else vmeta["speed_default"])
            self._state["voice_pitch"] = float(pitch if pitch is not None else vmeta["pitch_default"])
            if volume is not None:
                self._state["volume"] = max(0, min(100, int(volume)))
            if language is not None:
                self._state["language"] = "Hinglish" if "hing" in language.lower() else "English"
            self._save()

        # Persist compatible underlying Gemini Live voice in config_manager
        try:
            from memory.config_manager import save_voice, save_output_volume
            save_voice(vmeta["live_voice"])
            if volume is not None:
                save_output_volume(self._state["volume"])
        except Exception:
            pass
        return dict(self._state)

    def set_avatar_glow(self, intensity: float) -> float:
        val = max(0.2, min(2.0, float(intensity)))
        with self._lock:
            self._state["avatar_glow_intensity"] = round(val, 2)
            self._save()
        return val

    def set_animation_quality(self, quality: str) -> str:
        q = str(quality or "high").strip().lower()
        if q in ("low", "low_cpu", "low_memory"):
            q = "low"
        elif q in ("balanced", "medium", "normal"):
            q = "balanced"
        else:
            q = "high"
        with self._lock:
            self._state["animation_quality"] = q
            self._save()
        return q

    def get_avatar_expression_params(self) -> dict[str, Any]:
        with self._lock:
            emo = self._state.get("emotion", "affectionate")
            glow_mult = float(self._state.get("avatar_glow_intensity", 1.0))
        emeta = EMOTION_STATES.get(emo, EMOTION_STATES["affectionate"])
        return {
            "emotion": emo,
            "glow_rgb": emeta["glow_rgb"],
            "glow_intensity": glow_mult,
            "smile_bias": emeta["smile"],
        }

    def get_voice_delivery_params(self) -> dict[str, Any]:
        with self._lock:
            vcode = self._state.get("voice_code", "Kore")
            emo = self._state.get("emotion", "affectionate")
            vmeta = VOICE_CATALOG.get(vcode, VOICE_CATALOG["Kore"])
            emeta = EMOTION_STATES.get(emo, EMOTION_STATES["affectionate"])
            return {
                "voice_code": vcode,
                "live_voice": vmeta["live_voice"],
                "label": vmeta["label"],
                "speed": round(float(self._state.get("voice_speed", 1.0)) * emeta["speed"], 2),
                "pitch": round(float(self._state.get("voice_pitch", 1.0)) * emeta["pitch"], 2),
                "volume": int(self._state.get("volume", 80)),
                "language": self._state.get("language", "Hinglish"),
                "emotion": emo,
                "tone": emeta["tone"],
            }

    def build_system_prompt_Injection(self) -> str:
        with self._lock:
            mode = self._state.get("personality_mode", "affectionate_companion")
            emo = self._state.get("emotion", "affectionate")
            lang = self._state.get("language", "Hinglish")
            vcode = self._state.get("voice_code", "Kore")
            mild = bool(self._state.get("mild_playful_language", True))
        pmeta = PERSONALITY_MODES.get(mode, PERSONALITY_MODES["affectionate_companion"])
        emeta = EMOTION_STATES.get(emo, EMOTION_STATES["affectionate"])
        vmeta = VOICE_CATALOG.get(vcode, VOICE_CATALOG["Kore"])
        return (
            f"[SILENT V2 IDENTITY & PERSONALITY]\n"
            f"- Identity: You are SILENT (SILENT V2). Always introduce yourself as SILENT. Never use old names.\n"
            f"- Active Personality Mode: {pmeta['name']} — {pmeta['system_directive']}\n"
            f"- Current Emotional State: {emo.upper()} (delivery tone: {emeta['tone']}).\n"
            f"- Active Voice Profile: {vmeta['label']} ({vmeta['style']}).\n"
            f"- Preferred Language Style: {lang}.\n"
            f"- Playful Banter Policy: {'Mild playful teasing allowed when friendly; never abusive, discriminatory, or cruel.' if mild else 'Keep language strictly polite.'}"
        )

    def synthesize_voice_preview_wav(self, voice_code: str | None = None) -> bytes:
        """Generate a clean chime/formant preview WAV buffer for testing speaker output and avatar lipsync."""
        vcode = voice_code or self._state.get("voice_code", "Kore")
        vmeta = VOICE_CATALOG.get(vcode, VOICE_CATALOG["Kore"])
        sr = 24000
        dur = 0.65
        n = int(sr * dur)
        f0 = 245.0 * float(vmeta.get("pitch_default", 1.0)) if vmeta.get("gender") == "female" else 135.0
        buf = BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            samples = bytearray()
            for i in range(n):
                t = i / sr
                env = math.sin(math.pi * t / dur) ** 0.7
                val = env * 0.45 * (math.sin(2 * math.pi * f0 * t) + 0.5 * math.sin(2 * math.pi * (f0 * 2.0) * t))
                s16 = max(-32767, min(32767, int(val * 32767)))
                samples += int(s16).to_bytes(2, byteorder="little", signed=True)
            wf.writeframes(bytes(samples))
        return buf.getvalue()

    def run_audio_diagnostics(self) -> dict[str, Any]:
        """Inspect microphone and speaker configuration and return a structured diagnostic report."""
        from memory.config_manager import get_input_device, get_output_device
        in_dev = get_input_device() or "System Default Microphone"
        out_dev = get_output_device() or "System Default Speaker"
        vp = self.get_voice_delivery_params()
        return {
            "ok": True,
            "input_device": in_dev,
            "output_device": out_dev,
            "active_voice": vp["label"],
            "live_voice": vp["live_voice"],
            "volume": vp["volume"],
            "speed": vp["speed"],
            "pitch": vp["pitch"],
            "sample_rate_in_hz": 16000,
            "sample_rate_out_hz": 24000,
            "message": f"Audio diagnostics OK · Mic='{in_dev}' (16 kHz) · Speaker='{out_dev}' (24 kHz) · Voice='{vp['label']}' ({vp['volume']}%).",
        }


PERSONALITY_ENGINE = PersonalityEmotionEngine()

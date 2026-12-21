"""Consent-based local speaker profile store and voice preferences.

This module deliberately does not infer gender or identity from appearance/voice.
Audio embeddings are supplied by an optional, separately configured recognizer.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
PROFILE_FILE = ROOT / "config" / "speaker_profiles.json"
ALLOWED_VOICES = {"female", "male", "default"}
VOICE_MAP = {"female": "Kore", "male": "Charon", "default": ""}

def _load() -> dict:
    try:
        data = json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"speakers": {}}
    except Exception:
        return {"speakers": {}}

def _save(data: dict) -> None:
    PROFILE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = PROFILE_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temp.replace(PROFILE_FILE)

def enroll(name: str, embedding: Iterable[float], *, consent: bool = False, voice: str = "default") -> str:
    name = str(name or "").strip()
    if not consent:
        return "Enrollment not saved: speaker consent is required."
    if not name:
        return "Please provide a speaker name."
    vector = [float(x) for x in embedding]
    if len(vector) < 8 or not all(math.isfinite(x) for x in vector):
        return "Embedding invalid: expected at least 8 finite numeric values."
    if voice not in ALLOWED_VOICES:
        return "Voice preference must be female, male, or default; it is a user-selected preference, not gender detection."
    data = _load()
    data.setdefault("speakers", {})[name.casefold()] = {"name": name, "embedding": vector, "voice": voice}
    _save(data)
    return f"Speaker profile saved for {name}; voice preference: {voice}."

def match(embedding: Iterable[float], threshold: float = 0.82) -> dict | None:
    threshold = max(0.60, min(0.98, float(threshold)))
    vector = [float(x) for x in embedding]
    norm = math.sqrt(sum(x*x for x in vector))
    if not norm:
        return None
    best = None
    for record in _load().get("speakers", {}).values():
        ref = record.get("embedding", [])
        if len(ref) != len(vector):
            continue
        ref_norm = math.sqrt(sum(float(x)*float(x) for x in ref))
        if not ref_norm:
            continue
        score = sum(a*float(b) for a, b in zip(vector, ref)) / (norm * ref_norm)
        if score >= threshold and (best is None or score > best["score"]):
            best = {"name": record.get("name", "Unknown"), "voice": record.get("voice", "default"), "score": score}
    return best

def remove(name: str) -> bool:
    data = _load()
    key = str(name or "").casefold()
    if key not in data.get("speakers", {}):
        return False
    del data["speakers"][key]
    _save(data)
    return True


def tts_voice_for(name: str) -> str | None:
    """Return the Gemini TTS voice explicitly selected for a matched speaker."""
    record = _load().get("speakers", {}).get(str(name or "").casefold())
    if not record:
        return None
    return VOICE_MAP.get(record.get("voice", "default"), "") or None

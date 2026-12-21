"""Optional consent-based speaker enrollment and explicit voice preferences."""
from __future__ import annotations
from pathlib import Path

def speaker_manager(parameters: dict, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action", "list")).strip().lower()
    from core import speaker_profiles
    if action == "list":
        data = speaker_profiles._load().get("speakers", {})
        return "Enrolled speakers: " + (", ".join(v.get("name", k) for k, v in data.items()) or "none")
    if action == "remove":
        name = str(p.get("name", "")).strip()
        return "Speaker profile removed." if speaker_profiles.remove(name) else "Speaker profile not found."
    if action == "set_voice":
        name = str(p.get("name", "")).strip()
        voice = str(p.get("voice", "default")).strip().lower()
        data = speaker_profiles._load()
        record = data.get("speakers", {}).get(name.casefold())
        if not record:
            return "Speaker profile not found."
        if voice not in speaker_profiles.ALLOWED_VOICES:
            return "Choose voice: female, male, or default. This is a voice preference, not gender inference."
        record["voice"] = voice
        speaker_profiles._save(data)
        return f"Voice preference for {record['name']} set to {voice}."
    if action == "enroll_audio":
        name = str(p.get("name", "")).strip()
        audio_path = Path(str(p.get("audio_path", "")).strip()).expanduser()
        if not bool(p.get("consent", False)):
            return "Speaker enrollment needs explicit consent from the person whose voice is recorded."
        if not audio_path.is_file():
            return "Provide a recorded WAV audio_path. No recording was made."
        try:
            from resemblyzer import VoiceEncoder, preprocess_wav
            wav = preprocess_wav(audio_path)
            embedding = VoiceEncoder().embed_utterance(wav)
            return speaker_profiles.enroll(name, embedding.tolist(), consent=True, voice=str(p.get("voice", "default")))
        except ImportError:
            return "Optional speaker recognition library missing. Install with: python -m pip install resemblyzer"
        except Exception as exc:
            return f"Speaker enrollment failed: {type(exc).__name__}: {exc}"
    if action == "match_audio":
        audio_path = Path(str(p.get("audio_path", "")).strip()).expanduser()
        if not audio_path.is_file():
            return "Provide a recorded WAV audio_path."
        try:
            from resemblyzer import VoiceEncoder, preprocess_wav
            embedding = VoiceEncoder().embed_utterance(preprocess_wav(audio_path))
            match = speaker_profiles.match(embedding.tolist(), float(p.get("threshold", 0.82)))
            return f"Matched speaker: {match['name']} (score {match['score']:.2f}), preferred voice: {match['voice']}" if match else "No enrolled speaker matched confidently. Ask the speaker their name; do not guess."
        except ImportError:
            return "Optional speaker recognition library missing. Install with: python -m pip install resemblyzer"
        except Exception as exc:
            return f"Speaker matching failed: {type(exc).__name__}: {exc}"
    return "Actions: list, enroll_audio, match_audio, set_voice, remove. Live-microphone matching is not enabled yet."

TOOL = {"name": "speaker_manager", "description": "Manage consent-based local speaker profiles from recorded WAV samples. Never infer gender. For unknown speakers, ask their name. Live-microphone matching is not enabled in this build.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING", "description": "list | enroll_audio | match_audio | set_voice | remove"}, "name": {"type": "STRING", "description": "Speaker's chosen name"}, "audio_path": {"type": "STRING", "description": "WAV recording path"}, "consent": {"type": "BOOLEAN", "description": "Explicit consent from the speaker to enroll their voice"}, "voice": {"type": "STRING", "description": "female | male | default, explicitly selected"}, "threshold": {"type": "NUMBER", "description": "Cosine similarity threshold, default 0.82"}}, "required": ["action"]}, "handler": speaker_manager}

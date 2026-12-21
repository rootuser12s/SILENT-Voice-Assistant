"""Optional, conservative emotional-language cue helper."""
from core.emotion_cues import infer_text_cues

def emotion_cues(parameters: dict, player=None) -> str:
    p = parameters or {}
    if not bool(p.get("enabled", False)):
        return "Emotion cues are off. Set enabled=true only when the user wants this analysis."
    result = infer_text_cues(str(p.get("text", "")))
    return f"Possible cue: {result['cue']} (confidence {result['confidence']:.2f}). {result['note']}"

TOOL = {"name": "emotion_cues", "description": "Optional conservative text-language cue analysis. It is not a reliable emotion detector or diagnosis. Use only when the user asks; phrase conclusions as possibilities and ask rather than assume.", "parameters": {"type": "OBJECT", "properties": {"text": {"type": "STRING", "description": "Text the user wants analyzed"}, "enabled": {"type": "BOOLEAN", "description": "Explicitly opt in to cue analysis"}}, "required": ["text", "enabled"]}, "handler": emotion_cues}

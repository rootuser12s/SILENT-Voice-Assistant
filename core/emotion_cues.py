"""Conservative text-based emotion cues; never treat them as facts or diagnoses."""
from __future__ import annotations
import re

_PATTERNS = {
    "frustration": (r"\b(frustrated|annoyed|angry|irritated|fed up|bakwas|pareshan|gussa)\b",),
    "sadness": (r"\b(sad|upset|down|depressed|dukhi|udaas|akela|lonely)\b",),
    "stress": (r"\b(stressed|overwhelmed|tension|pressure|anxious|ghabra|worried|pareshani)\b",),
    "happiness": (r"\b(happy|excited|great|awesome|khush|maza|badiya|mast)\b",),
}

def infer_text_cues(text: str) -> dict:
    """Return possible language cues with uncertainty and a user-friendly response hint."""
    source = str(text or "").strip()
    if not source:
        return {"cue": "unknown", "confidence": 0.0, "note": "No text to analyze."}
    low = source.casefold()
    hits = [label for label, patterns in _PATTERNS.items() if any(re.search(pattern, low) for pattern in patterns)]
    if len(hits) != 1:
        return {"cue": "uncertain", "confidence": 0.25 if hits else 0.0,
                "note": "Text alone cannot reliably reveal a person's feelings; ask gently rather than assume."}
    return {"cue": hits[0], "confidence": 0.45,
            "note": "This is only a weak language cue, not a fact. Respond with empathy and let the person correct you."}

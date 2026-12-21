"""Gemini image generation. Requires a Gemini API key and an image-capable model."""
from __future__ import annotations
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "api_keys.json"
OUT_DIR = Path.home() / "Pictures" / "SILENT-Generated"
DEFAULT_MODEL = "gemini-2.5-flash-image"

def _api_key() -> str:
    try:
        return str(json.loads(CONFIG.read_text(encoding="utf-8")).get("gemini_api_key", "")).strip()
    except Exception:
        return ""

def generate_image(parameters: dict, player=None) -> str:
    p = parameters or {}
    prompt = str(p.get("prompt", "")).strip()
    if not prompt:
        return "Please provide an image idea or prompt."
    key = _api_key()
    if not key:
        return "Gemini API key not found in config/api_keys.json. No image was generated."
    model = str(p.get("model", DEFAULT_MODEL)).strip() or DEFAULT_MODEL
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=120_000))
        polished = prompt
        if bool(p.get("improve_prompt", True)):
            try:
                from core import gemini
                improved = gemini.call("Rewrite this as a detailed image-generation prompt. Preserve the user's intent. Return only the prompt:\n" + prompt, tier=gemini.SMART, timeout_ms=45000)
                if improved and getattr(improved, "text", "").strip():
                    polished = improved.text.strip()
            except Exception:
                pass
        response = client.models.generate_content(
            model=model,
            contents=polished,
            config=types.GenerateContentConfig(response_modalities=["TEXT", "IMAGE"]),
        )
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        saved = []
        for candidate in (getattr(response, "candidates", None) or []):
            content = getattr(candidate, "content", None)
            for part in (getattr(content, "parts", None) or []):
                inline = getattr(part, "inline_data", None)
                data = getattr(inline, "data", None) if inline else None
                mime = getattr(inline, "mime_type", "image/png") if inline else "image/png"
                if data:
                    ext = ".jpg" if "jpeg" in mime else ".png" if "png" in mime else ".webp" if "webp" in mime else ".img"
                    safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", prompt[:32]).strip("_") or "image"
                    dest = OUT_DIR / f"{safe}_{len(saved)+1}{ext}"
                    dest.write_bytes(data)
                    saved.append(str(dest))
        if not saved:
            text = getattr(response, "text", "") or ""
            return f"Gemini returned no image bytes. Model: {model}. Response: {text[:600]}"
        return "Generated image(s):\n" + "\n".join(saved) + f"\nModel: {model}\nPrompt used: {polished}"
    except Exception as exc:
        return f"Image generation failed ({type(exc).__name__}): {exc}. Check API access, quota, model availability, and network."

TOOL = {"name": "generate_image", "description": "Generate an image directly with the user's Gemini API key, improve the prompt with Gemini first, and save output to Pictures/SILENT-Generated. This calls the external API and uses API quota. Use only for explicit image-generation requests.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING", "description": "Image idea or detailed prompt"}, "model": {"type": "STRING", "description": "Image-capable Gemini model; default gemini-2.5-flash-image"}, "improve_prompt": {"type": "BOOLEAN", "description": "Use Gemini to improve the prompt first"}}, "required": ["prompt"]}, "handler": generate_image}

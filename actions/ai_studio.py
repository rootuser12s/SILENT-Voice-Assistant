"""Safe hand-off to supported AI web apps without another API key.

SILENT prepares the prompt itself, copies it locally, and opens the selected
official site. It does not scrape private sessions, bypass login, or submit
anything to a third party automatically.
"""
from __future__ import annotations
import webbrowser
from urllib.parse import urlparse

try:
    import pyperclip
except Exception:
    pyperclip = None

TARGETS = {
    "gemini": "https://gemini.google.com/app",
    "chatgpt": "https://chatgpt.com/",
    "claude": "https://claude.ai/new",
}


def open_ai_studio(parameters: dict, player=None) -> str:
    target = str(parameters.get("target", "gemini")).strip().lower()
    prompt = str(parameters.get("prompt", "")).strip()
    target_url = TARGETS.get(target, "")
    if target == "custom":
        target_url = str(parameters.get("url", "")).strip()
        parsed = urlparse(target_url)
        if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
            return "Custom AI URL must be a valid HTTPS URL without embedded credentials."
    elif not target_url:
        return f"Unsupported AI target '{target}'. Choose one of: {', '.join(TARGETS)}, or custom with an HTTPS url."
    if not prompt:
        return "No prompt supplied. SILENT should prepare the complete prompt before opening an AI site."

    copied = False
    if pyperclip is not None:
        try:
            pyperclip.copy(prompt)
            copied = True
        except Exception:
            copied = False
    try:
        opened = bool(webbrowser.open(target_url, new=2))
    except Exception as exc:
        return f"Could not open {target}: {type(exc).__name__}: {exc}. Prompt was not submitted."
    if not opened:
        return f"Could not open the {target} website automatically. Open {TARGETS[target]} manually. Prompt was not submitted."
    if player:
        try:
            player.write_log(f"SYS: Opened {target} for an AI hand-off; no prompt was submitted automatically.")
        except Exception:
            pass
    clipboard_note = "Prompt copied to clipboard." if copied else "Clipboard access failed; prompt is returned below for manual copy."
    return (f"Opened {target} ({target_url}). {clipboard_note} For privacy and reliability, SILENT did not submit the prompt automatically. "
            f"Paste this prompt into the page:\n\n{prompt}")


TOOL = {
    "name": "open_ai_studio",
    "description": (
        "Hands a prepared prompt to an AI website without requiring that provider's API key. "
        "Use for image-generation requests or when the user explicitly wants Gemini, ChatGPT, or Claude's web app. "
        "Write a complete, specific prompt based on the user's request and pass it here. "
        "This opens the official website and copies the prompt; it does not upload files or press Send. "
        "Supports a custom HTTPS AI website when the user supplies its URL. The user remains in control of submission."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "target": {"type": "STRING", "description": "gemini | chatgpt | claude | custom"},
            "url": {"type": "STRING", "description": "For target=custom, the user's HTTPS URL for another AI website"},
            "prompt": {"type": "STRING", "description": "Complete prompt prepared by SILENT for the selected AI."},
        },
        "required": ["target", "prompt"],
    },
    "handler": open_ai_studio,
}

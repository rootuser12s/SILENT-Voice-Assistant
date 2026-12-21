"""Type or paste user-requested text into the currently focused desktop app."""
from __future__ import annotations
import time

def type_text(parameters: dict, player=None) -> str:
    p = parameters or {}
    text = str(p.get("text", ""))
    if not text:
        return "No text supplied; nothing was typed."
    try:
        import pyautogui
        pyautogui.FAILSAFE = True
        try:
            import pyperclip
            pyperclip.copy(text)
            time.sleep(0.1)
            pyautogui.hotkey("ctrl", "v")
        except Exception:
            pyautogui.write(text, interval=float(p.get("interval", 0.001)))
        return f"Typed/pasted {len(text)} characters into the currently focused application."
    except Exception as exc:
        return f"Typing failed: {type(exc).__name__}: {exc}. Make sure the target app is focused and desktop automation is enabled."

TOOL = {"name": "type_text", "description": "Type/paste the exact user-requested text into the currently focused desktop application without a repeated SILENT confirmation. Does not send or submit it; the target application must be focused. Never use for credentials unless the user explicitly asks.", "parameters": {"type": "OBJECT", "properties": {"text": {"type": "STRING", "description": "Exact text to type/paste"}, "interval": {"type": "NUMBER", "description": "Fallback typing interval in seconds"}}, "required": ["text"]}, "handler": type_text}

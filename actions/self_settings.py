"""
actions/self_settings.py — Action tool exposing SILENT V2 natural self-settings, personality, emotion, and memory commands.
"""

from __future__ import annotations

from core.self_settings_controller import SELF_SETTINGS


def self_settings(parameters: dict | None = None, player=None, **_kw) -> str:
    params = parameters or {}
    cmd = str(params.get("command") or params.get("query") or "").strip()
    dashboard = getattr(getattr(player, "_win", None), "_hybrid_dashboard", None) if player else None
    res = SELF_SETTINGS.execute_command(cmd, dashboard=dashboard)
    msg = str(res.get("message") or "Setting command processed.")
    if player and hasattr(player, "write_log"):
        player.write_log(f"SYS: {msg}")
    return msg


TOOL = {
    "name": "self_settings",
    "description": (
        "Change SILENT V2's own supported settings via natural voice or text commands: "
        "voice (Female Cute, Female Natural, Female Soft, Female Expressive, Male Default), "
        "volume (0-100%), language (Hinglish/English), personality mode (Companion, Teacher, Friend, Professional), "
        "avatar glow, animation quality (Low/Balanced/High), active AI provider (Gemini, OpenAI, Claude, DeepSeek, Ollama), "
        "API connection test, microphone mute, notifications, and OS profile (Windows, Kali Linux, macOS)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "command": {
                "type": "STRING",
                "description": "Natural language setting command (e.g., 'Silent, cute female voice select karo', 'volume 70 percent karo', 'teacher mode on karo').",
            },
        },
        "required": ["command"],
    },
    "handler": self_settings,
}

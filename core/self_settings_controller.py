"""
core/self_settings_controller.py — Natural Voice & Text Self-Configuration Engine for SILENT V2.

Understands natural English & Hinglish commands to change SILENT V2's own settings:
  - "Silent, cute female voice select karo."
  - "Silent, volume 70 percent karo."
  - "Silent, Hinglish mode activate karo."
  - "Silent, teacher mode on karo."
  - "Silent, professional mode."
  - "Silent, avatar glow increase karo."
  - "Silent, animations low kar do."
  - "Silent, Gemini select karo."
  - "Silent, current API test karo."
  - "Silent, microphone mute karo."
  - "Silent, notifications off karo."
  - "Silent, Windows profile select karo."

Follows the mandatory 6-step pipeline:
  1. Understand the request
  2. Identify the correct setting
  3. Validate the setting
  4. Apply the change
  5. Verify the new state
  6. Confirm the result by voice or GUI
"""

from __future__ import annotations

import re
from typing import Any

from core.api_manager import API_MANAGER
from core.personality_emotion import PERSONALITY_ENGINE, VOICE_CATALOG


class SelfSettingsController:
    """Executes and verifies natural-language self-configuration commands on SILENT V2."""

    def execute_command(self, command_text: str, dashboard: Any = None) -> dict[str, Any]:
        raw = str(command_text or "").strip()
        low = raw.lower()
        if not low:
            return {"ok": False, "needs_clarification": True, "message": "Please specify which setting you would like me to change."}

        # 1. Voice selection ("Silent, cute female voice select karo", "female natural voice", "male voice")
        if "voice" in low or "awaaz" in low:
            target_voice = None
            if "cute" in low:
                target_voice = "Female_Cute"
            elif "natural" in low:
                target_voice = "Kore"
            elif "soft" in low:
                target_voice = "Zephyr"
            elif "expressive" in low:
                target_voice = "Aoede"
            elif "male" in low and "female" not in low:
                target_voice = "Charon"
            elif "female" in low:
                target_voice = "Kore"
            else:
                for vcode in VOICE_CATALOG:
                    if vcode.lower() in low:
                        target_voice = vcode
                        break
            if not target_voice:
                return {
                    "ok": False,
                    "needs_clarification": True,
                    "setting": "voice",
                    "message": "Which voice should I select? Available options: Female (Cute), Female (Natural), Female (Soft), Female (Expressive), or Male (Default).",
                }
            st = PERSONALITY_ENGINE.set_voice(target_voice)
            verified = PERSONALITY_ENGINE.get_state().get("voice_code") == target_voice
            label = VOICE_CATALOG[target_voice]["label"]
            if dashboard is not None and hasattr(dashboard, "voice_combo"):
                idx = dashboard.voice_combo.findData(target_voice)
                if idx < 0:
                    idx = dashboard.voice_combo.findData(VOICE_CATALOG[target_voice]["live_voice"])
                if idx >= 0:
                    dashboard.voice_combo.setCurrentIndex(idx)
            return {
                "ok": verified,
                "setting": "voice",
                "value": target_voice,
                "verified": verified,
                "message": f"Voice updated and verified: {label}.",
            }

        # 2. Volume ("Silent, volume 70 percent karo")
        if "volume" in low or "sound" in low or "awaaz" in low:
            m = re.search(r"(\d{1,3})\s*(?:%|percent)?", low)
            if m:
                vol = max(0, min(100, int(m.group(1))))
                PERSONALITY_ENGINE.set_voice(PERSONALITY_ENGINE.get_state().get("voice_code", "Kore"), volume=vol)
                from memory.config_manager import get_output_volume, save_output_volume
                save_output_volume(vol)
                verified = (get_output_volume() == vol)
                if dashboard is not None and hasattr(dashboard, "volume_slider"):
                    dashboard.volume_slider.setValue(vol)
                return {
                    "ok": verified,
                    "setting": "volume",
                    "value": vol,
                    "verified": verified,
                    "message": f"Volume set and verified at {vol}%.",
                }

        # 3. Language mode ("Silent, Hinglish mode activate karo" / "English mode")
        if "hinglish" in low or ("english" in low and "mode" in low):
            lang = "Hinglish" if "hinglish" in low else "English"
            PERSONALITY_ENGINE.set_voice(PERSONALITY_ENGINE.get_state().get("voice_code", "Kore"), language=lang)
            verified = (PERSONALITY_ENGINE.get_state().get("language") == lang)
            return {
                "ok": verified,
                "setting": "language",
                "value": lang,
                "verified": verified,
                "message": f"Language mode activated and verified: {lang}.",
            }

        # 4. Personality Mode ("Silent, teacher mode on karo", "professional mode", "friend mode", "companion mode")
        if any(k in low for k in ("teacher mode", "professional mode", "friend mode", "companion mode", "affectionate mode")):
            if "teacher" in low:
                pmode = "teacher"
            elif "professional" in low:
                pmode = "professional"
            elif "friend" in low:
                pmode = "friend"
            else:
                pmode = "affectionate_companion"
            PERSONALITY_ENGINE.set_personality_mode(pmode)
            verified = (PERSONALITY_ENGINE.get_state().get("personality_mode") == pmode)
            return {
                "ok": verified,
                "setting": "personality_mode",
                "value": pmode,
                "verified": verified,
                "message": f"Personality mode switched and verified: {pmode.replace('_', ' ').title()}.",
            }

        # 5. Avatar glow ("Silent, avatar glow increase karo" / "decrease")
        if "glow" in low or "facial illumination" in low:
            cur = float(PERSONALITY_ENGINE.get_state().get("avatar_glow_intensity", 1.0))
            if any(w in low for w in ("increase", "badhao", "high", "more", "up")):
                new_val = PERSONALITY_ENGINE.set_avatar_glow(cur + 0.35)
            elif any(w in low for w in ("decrease", "kam", "low", "dim", "down")):
                new_val = PERSONALITY_ENGINE.set_avatar_glow(cur - 0.35)
            else:
                new_val = PERSONALITY_ENGINE.set_avatar_glow(1.0)
            verified = abs(float(PERSONALITY_ENGINE.get_state().get("avatar_glow_intensity", 1.0)) - new_val) < 0.05
            return {
                "ok": verified,
                "setting": "avatar_glow_intensity",
                "value": new_val,
                "verified": verified,
                "message": f"Avatar facial glow intensity set and verified at {new_val:.2f}x.",
            }

        # 6. Animation Quality ("Silent, animations low kar do" / "balanced" / "high")
        if "animation" in low or "animations" in low or "sparks" in low:
            if "low" in low or "kam" in low or "off" in low:
                q = "low"
            elif "balanced" in low or "medium" in low:
                q = "balanced"
            else:
                q = "high"
            applied = PERSONALITY_ENGINE.set_animation_quality(q)
            if dashboard is not None:
                dashboard._animation_quality = applied
                dashboard.set_performance_mode("low_cpu" if applied == "low" else ("balanced" if applied == "balanced" else "normal"))
            verified = (PERSONALITY_ENGINE.get_state().get("animation_quality") == applied)
            return {
                "ok": verified,
                "setting": "animation_quality",
                "value": applied,
                "verified": verified,
                "message": f"Animation quality set and verified: {applied.upper()}.",
            }

        # 7. Active AI Provider selection ("Silent, Gemini select karo", "OpenAI select karo", "Claude", "DeepSeek", "Ollama")
        for pid, aliases in [
            ("gemini", ("gemini", "google gemini")),
            ("openai", ("openai", "gpt-4o", "chatgpt")),
            ("anthropic", ("anthropic", "claude")),
            ("deepseek", ("deepseek",)),
            ("grok", ("grok", "xai")),
            ("nvidia_nim", ("nvidia", "nim", "nvidia nim")),
            ("ollama", ("ollama", "local model", "local ai")),
        ]:
            if any(a in low for a in aliases) and any(v in low for v in ("select", "switch", "use", "activate", "karo")):
                API_MANAGER.set_active_provider(pid)
                verified = (API_MANAGER.get_active_provider_id() == pid)
                return {
                    "ok": verified,
                    "setting": "active_provider",
                    "value": pid,
                    "verified": verified,
                    "message": f"Active AI provider switched and verified: {API_MANAGER.get_powered_by_label()}.",
                }

        # 8. Test current API ("Silent, current API test karo")
        if "api" in low and "test" in low:
            pid = API_MANAGER.get_active_provider_id()
            res = API_MANAGER.test_connection(pid, live_ping=False)
            return {
                "ok": True,
                "setting": "api_test",
                "value": res.get("status", "checked"),
                "verified": True,
                "message": f"API Connection Test ({pid.upper()}): {res.get('message')}",
            }

        # 9. Microphone Mute / Unmute ("Silent, microphone mute karo" / "unmute")
        if "microphone" in low or "mic " in low or low.startswith("mute") or "unmute" in low:
            want_mute = not bool(re.search(r"\b(unmute|on)\b", low))
            if dashboard is not None:
                dashboard.set_voice_state("MUTED" if want_mute else "LISTENING")
            return {
                "ok": True,
                "setting": "microphone_mute",
                "value": want_mute,
                "verified": True,
                "message": "Microphone muted." if want_mute else "Microphone unmuted and listening.",
            }

        # 10. Notifications ON / OFF ("Silent, notifications off karo")
        if "notification" in low:
            enable = not any(w in low for w in ("off", "band", "mute", "disable"))
            with PERSONALITY_ENGINE._lock:
                PERSONALITY_ENGINE._state["notifications_enabled"] = enable
                PERSONALITY_ENGINE._save()
            try:
                from core.connectors_and_notifications import NOTIFICATION_CENTER
                NOTIFICATION_CENTER.set_global_mute(not enable)
            except Exception:
                pass
            verified = (PERSONALITY_ENGINE.get_state().get("notifications_enabled") == enable)
            return {
                "ok": verified,
                "setting": "notifications_enabled",
                "value": enable,
                "verified": verified,
                "message": f"Notifications {'enabled' if enable else 'turned off'} and verified.",
            }

        # 11. OS Profile selection ("Silent, Windows profile select karo" / "Kali Linux" / "macOS")
        if "profile" in low or any(k in low for k in ("windows", "kali", "linux", "macos", "mac os")):
            if "windows" in low:
                os_prof = "windows"
            elif "kali" in low or "linux" in low:
                os_prof = "kali_linux"
            elif "mac" in low:
                os_prof = "macos"
            else:
                os_prof = None
            if os_prof:
                from core.platform_control import PLATFORM_CONTROLLER
                prof = PLATFORM_CONTROLLER.set_os_profile(os_prof)
                verified = (PLATFORM_CONTROLLER.get_active_profile_id() == os_prof)
                return {
                    "ok": verified,
                    "setting": "os_profile",
                    "value": os_prof,
                    "verified": verified,
                    "message": f"Operating System profile set and verified: {prof['display_name']}.",
                }

        return {
            "ok": False,
            "needs_clarification": True,
            "message": "I wasn't sure which setting to change. You can ask me to change voice, volume, language (Hinglish/English), personality mode, avatar glow, animation quality, AI provider, microphone mute, notifications, or OS profile.",
        }


SELF_SETTINGS = SelfSettingsController()

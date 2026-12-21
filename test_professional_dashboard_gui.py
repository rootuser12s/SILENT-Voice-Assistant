"""Static regression checks for the reference-matched SILENT V2 GUI."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ui = (ROOT / "ui.py").read_text(encoding="utf-8")
checks = {
    "reference brain stage asset is bundled": (ROOT / "assets" / "brain_command_center.webp").exists(),
    "dashboard has status, AI feature, phone and live chat panels": all(x in ui for x in ("SYSTEM STATUS", "AI FEATURES", "PHONE CONNECTION", "CHAT WITH SILENT V2")),
    "full command-center dashboard hides duplicate legacy chrome": "self._legacy_header.hide()" in ui and "self._legacy_footer.hide()" in ui,
    "animated binary rain, per-neuron sparks and pseudo-3D brain rotation remain active": "BINARY NEURAL NETWORK" in ui and "for _ in range(720)" in ui and "p.drawText(x, y, \"1\" if" in ui and "self._rotation" in ui and "perspective_x" in ui and "total_bolts = len(self._lightning_seed)" in ui and "range(512)" in ui and "w // 8" in ui,
    "microphone button routes to existing mute backend": 'self.mic_btn=QPushButton("🎙")' in ui and 'self._hybrid_dashboard.mic_btn.clicked.connect(self._toggle_mute)' in ui,
    "typed chat routes to the existing assistant callback": "callback = self.on_text_command" in ui and "threading.Thread(target=callback, args=(text,), daemon=True).start()" in ui,
    "visual controls persist without replacing the existing config": all(x in ui for x in ("brain_hud_sparks", "brain_hud_binary_rain", "brain_hud_animation")),
    "phone status stays honest until pairing callback confirms": 'self.phone_badge.setText("▣  PHONE LINK · CONNECTED" if connected else "▣  PHONE LINK · READY TO PAIR")' in ui,
    "settings, controls, theme, brain, audio, voice and API actions are present": all(x in ui for x in ("self.settings_btn", "self.controls_btn", "self.customize_btn", "self.brain_btn", "self.audio_btn", "self.voice_btn", "self.api_btn")),
}
for label, ok in checks.items():
    print(("PASS" if ok else "FAIL") + " " + label)
if not all(checks.values()):
    raise SystemExit(1)

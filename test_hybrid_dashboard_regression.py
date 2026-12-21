from pathlib import Path
import re

src = Path('ui.py').read_text(encoding='utf-8')
checks = {
    'microphone meter slot defines its state (no NameError)': bool(re.search(r'def set_mic_level\(self, level\):(?:(?!\n    def ).)*?state\s*=\s*str\(getattr\(self\.visual', src, re.S)),
    'animated binary rain is painted': 'BINARY NEURAL NETWORK' in src and 'p.drawText(x, y, "1" if' in src,
    'visible microphone button exists and is wired': 'self.mic_btn=QPushButton("🎙")' in src and 'self._hybrid_dashboard.mic_btn.clicked.connect(self._toggle_mute)' in src,
    'Gemini API key shortcut exists and is wired': 'self.api_btn=QPushButton("☁  Gemini API Key")' in src and 'self._hybrid_dashboard.api_btn.clicked.connect(self._show_setup)' in src,
    'setup overlay is raised and recentered': 'ov.raise_()' in src and 'QTimer.singleShot(0, _centre_setup)' in src,
    'voice state drives brain visual': 'self.visual.set_voice_state(state)' in src,
}
for name, ok in checks.items():
    print(('PASS' if ok else 'FAIL') + ' ' + name)
if not all(checks.values()):
    raise SystemExit(1)

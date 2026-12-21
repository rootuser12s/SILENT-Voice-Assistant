from pathlib import Path

ROOT = Path(__file__).resolve().parent
ui = (ROOT / 'ui.py').read_text(encoding='utf-8')
main = (ROOT / 'main.py').read_text(encoding='utf-8')

checks = {
    'reference dashboard has a live conversation panel': 'LIVE CONVERSATION' in ui and 'self.chat_view=QTextEdit()' in ui,
    'typed chat input and Return-to-send are wired': 'self.chat_input.returnPressed.connect(self.submit_chat)' in ui and 'self.chat_send.clicked.connect(self.submit_chat)' in ui,
    'dashboard sends text through the existing backend callback': 'callback = self.on_text_command' in ui and 'self._win._hybrid_dashboard.on_text_command = cb' in ui,
    'dashboard chat is fed from the live system log signal': 'self._log_sig.connect(self._hybrid_dashboard.append_chat_text)' in ui,
    'dashboard metrics update without a subprocess': 'proc.memory_info().rss' in ui and 'self._metrics_timer.start' in ui,
    'voice states remain wired to the dashboard': 'dashboard.set_voice_state(state)' in ui,
    'assistant prompt asks for prompt turn-taking and no ignored follow-up': 'FAST TURN-TAKING' in main and 'Do not ignore a new user turn' in main,
    'phone notification capability is described honestly': 'PHONE CAPABILITY HONESTY' in main and 'authorized phone-notification bridge' in main,
}
failed = []
for label, ok in checks.items():
    print(('PASS' if ok else 'FAIL') + ' ' + label)
    if not ok:
        failed.append(label)
if failed:
    raise SystemExit(1)

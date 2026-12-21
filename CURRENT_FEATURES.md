# SILENT V2 — CURRENT WORKING FEATURES INVENTORY (`CURRENT_FEATURES.md`)

| Subsystem | Module(s) | Status & Capabilities |
| :--- | :--- | :--- |
| **Unified Holographic GUI** | `ui.py`, `core/offscreen_renderer.py`, `core/avatar_face_engine.py` | 1672×941 Holographic AI Command Center with rotating 3D neural brain, rippling background eyes, RMS audio-lipsynced female avatar, reactor core, and responsive DPI scaling |
| **Multi-Provider AI Engine** | `core/api_manager.py`, `core/llm_client.py`, `core/gemini.py` | Supports Google Gemini (default), OpenAI, Anthropic Claude, DeepSeek, Groq, OpenRouter, Ollama (local offline AI), and custom OpenAI-compatible endpoints |
| **Voice Input & Output** | `core/stt.py`, `core/tts.py`, `core/audio_devices.py`, `core/echo.py`, `core/viseme.py`, `core/wake_word.py` | Microphone capture, echo cancellation, wake-word detection, Edge-TTS / pyttsx3 / Gemini Live voice output, and `Female (Cute)` / `Female (Natural)` / `Male (Deep)` voices |
| **Personality & Emotion Engine** | `core/personality_emotion.py`, `core/self_settings_controller.py` | 4 selectable modes (`Affectionate Companion` default, `Teacher`, `Friend`, `Professional`), 15 emotional states, and natural voice/text self-settings control |
| **Study & Exam Tutoring Mode** | `core/study_mode.py`, `core/document_engine.py`, `actions/study_assistant.py` | PDF/DOCX/PPTX/Image/Code syllabus upload, unit-wise English/Hinglish explanations, notes, worked examples, flashcards, Viva & 20-MCQ generator |
| **Memory & Adaptive Learning** | `memory/memory_manager.py`, `core/adaptive_learning.py` | Long-term fact storage, habit/preference learning, safe PC environment indexing, and verified memory deletion with audit trail |
| **Desktop & OS Automation** | `core/platform_control.py`, `actions/*` (33 action modules) | Windows 10/11, Kali Linux, and macOS profiles, app launching, browser automation, file management, system monitoring, and risk-gated terminal execution |
| **Mobile Companion & QR Pairing** | `dashboard/server.py`, `dashboard/static/login.html`, `dashboard/static/app.html` | LAN IP detection, QR code pairing, token authentication, device revocation, mobile text chat, and Web Speech API voice I/O |

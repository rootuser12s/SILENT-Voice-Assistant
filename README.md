<div align="center">

# SILENT — AI Voice Assistant

### Free JARVIS-style AI voice assistant for Windows & Linux

![SILENT demo](assets/demo.gif)

![SILENT command center](assets/command_center_preview.png)

**Talk to it. It listens, sees your screen, and controls your computer.**

⭐ Star this repo if you like it — it helps a student project grow!

</div>

SILENT is a desktop AI voice assistant with a holographic command-center GUI,
built as a personal learning project. It talks, listens, sees your screen,
controls your computer, and helps with study, documents, browsing and
automation — on **Windows 10/11** and **Linux (Kali / Ubuntu / Debian)**.

> **Learning project:** SILENT was built by a student to learn
> cybersecurity and AI. It is shared for learning and experimentation.
> Use it only on your own computer and accounts.

## Features

- **Holographic GUI** — animated avatar with audio-synced lip movement,
  blinking, neural-brain animation and a command-center dashboard (PyQt6)
- **Voice conversation** — talk to SILENT and hear replies (Gemini Live)
- **Multi-provider AI** — Google Gemini (default), OpenAI, Anthropic Claude,
  DeepSeek, Ollama (local models) and custom OpenAI-compatible endpoints;
  switch providers at runtime from the GUI, no code editing
- **Computer control** — open apps, manage files, control mouse/keyboard,
  take screenshots and understand what is on screen
- **Browser automation** — search the web and control a browser (Playwright)
- **Study mode** — upload PDF/DOCX/PPTX notes or a syllabus and get
  explanations, notes, exam answers and MCQ quizzes (English & Hinglish)
- **Document understanding** — read and summarise PDF, Word, PowerPoint,
  Excel/CSV and image files
- **Phone dashboard** — control SILENT from your phone on the same network
- **Plugins** — Gmail, Calendar, WhatsApp, smart-home and more plugin hooks
- **Memory** — remembers preferences and context across sessions

## Requirements

- **Python 3.11, 3.12 or 3.13** (64-bit) with `pip`
- Windows 10/11 **or** Linux (Kali / Ubuntu / Debian)
- A microphone and speakers/headphones for voice
- A free **Google Gemini API key** — get one at
  [Google AI Studio](https://aistudio.google.com/apikey)
- Internet connection for cloud AI providers (Ollama works offline)

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/rootuser12s/SILENT-Voice-Assistant.git
cd SILENT-Voice-Assistant
```

### 2. Create a virtual environment (recommended)

**Windows (PowerShell / CMD):**
```bat
python -m venv .venv
.venv\Scripts\activate
```

**Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> Windows users can instead double-click **`INSTALL_WINDOWS.bat`**,
> which sets everything up automatically.
> Linux users can run **`./install_kali.sh`**.

### 4. Add your API key

Start SILENT once (step 5) — on first launch the setup screen asks for
your API key. Paste your own Gemini API key there. It is stored locally in
`config/api_keys.json` on your computer only.

**Never share your API key and never commit it to GitHub.**
The `.gitignore` in this repo already excludes key files.

Alternatively, copy `.env.example` to `.env` and fill in your key there.

### 5. Run SILENT

```bash
python main.py
```

**Windows:** double-click `RUN_WINDOWS.bat`
**Linux:** `./run_kali.sh`

## Usage

1. Launch SILENT and complete the first-time setup (OS profile + API key).
2. Click the microphone / talk button and speak, or type in the chat box.
3. Try commands like:
   - "Open YouTube and search lo-fi music"
   - "Explain Unit 1 of my syllabus in Hinglish" (after uploading notes)
   - "Take a screenshot and tell me what is on my screen"
   - "Create a presentation on cybersecurity basics"
4. Change AI provider, voice and settings anytime from **Settings** in the GUI.

## Project structure

```
main.py          Entry point — starts the assistant
gui/             Holographic command-center interface
core/            Avatar engine, API manager, memory, study mode, vision
actions/         Things SILENT can do (browser, files, apps, documents)
plugins/         Optional plugins (Gmail, Calendar, WhatsApp, ...)
dashboard/       Phone remote-control dashboard
config/          Local settings (your API keys live here — never shared)
assets/          Avatar and hologram artwork
```

## Tech stack

- **Python 3.11+** · **PyQt6** (GUI) · **NumPy** (avatar rendering)
- **Google Gemini Live** (voice) · multi-provider AI routing
- **Playwright** (browser control) · **OpenCV / Pillow / mss** (vision)
- **FastAPI + Uvicorn** (phone dashboard) · **psutil** (system monitor)

## Author

**Suleman** — BCA student, Jalandhar, Punjab, India.
Learning cybersecurity and AI automation.
[GitHub](https://github.com/rootuser12s) ·
[LinkedIn](https://www.linkedin.com/in/suleman-suleman-34423a416)

## License

See [LICENSE](LICENSE). Shared for learning purposes.

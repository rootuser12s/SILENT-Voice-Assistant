# SILENT V2 — Advanced AI Assistant (Holographic AI Command Center)

## Overview
**SILENT V2** is a full-featured desktop AI command center for **Windows 10/11** and **Kali Linux / Ubuntu / Debian** featuring:
1. **Exact Reference Image 1 Holographic Command Center GUI (`ui.py`, `core/offscreen_renderer.py`)**:
   - Single unified interface matching `Silent V2_ Holographic AI Command Center.png` (Reference Image 1) with zero GUI-switching toggles or multi-dashboard clutter.
   - `HybridBrainDashboard.paintEvent` renders the unified `HolographicSceneCompositor` canvas directly via `QPainter` + `QImage`, while transparent interactive controls are proportionally positioned in `resizeEvent` (`_layout_holographic_controls`) at exact Reference Image 1 coordinates.
2. **Holographic Animations (`core/avatar_face_engine.py`, `core/offscreen_renderer.py`)**:
   - **Central Female AI Avatar**: Soft cyan/blue breathing facial contour illumination, cheek circuit & earpiece glow, natural single/double eyelid blinking, subtle head movement, and real audio-synchronized mouth visemes (`_pcm_visemes` + `VisemeStream`) that start and stop with actual speech playback.
   - **Preserved Background Eye Hologram (`assets/eyes_hologram.webp`)**: Continuous water-ripple wave displacement and subtle holographic scanning light movement without altering or replacing the original eye artwork.
   - **Top-Center 360° Neural Brain**: Continuous smooth 3D rotational parallax, connected neural pathways, 44 pulsing synaptic nodes, and electrical perimeter arcs.
   - **Controlled Electric Sparks & Reactor Core**: Cyan electrical arcs around the avatar and holographic platform, rising floating energy particles with light trails, rotating platform rings, and Reactor Core expanding energy waves with `High`, `Balanced`, and `Low CPU` quality modes.
3. **Runtime Multi-Provider AI & API Management (`core/api_manager.py`, `APIManagerOverlay`)**:
   - Supports **Google Gemini** (default for Live Voice, Vision, Reasoning & Tools), **OpenAI**, **Anthropic Claude**, **DeepSeek**, **Ollama / Local Models**, and **Custom OpenAI-Compatible** endpoints.
   - Add, edit, remove, test (`Test API Connection`), and switch active providers at runtime from the GUI (`☁ Providers / API` or `Settings -> AI Providers & API Keys`) without editing source code.
   - Masked API keys (`mask_key`) and strict vision-capability validation (`supports_vision`) so text-only models (such as Qwen text or DeepSeek-Chat) never fake image analysis.
4. **Document & Image Understanding + Dedicated Study Mode (`core/document_engine.py`, `core/study_mode.py`, `StudyModeOverlay`, `actions/study_assistant.py`)**:
   - Upload **PDF**, **DOCX**, **PPTX**, **TXT/MD**, and **Images (`PNG`/`JPG`/`JPEG`/`WEBP`)** via the Chat `📎` button or `📚 Study Mode` overlay.
   - Automatic syllabus Subject & Unit parsing (`Unit 1`, `Unit 2`, ...), **English & Hinglish** explanations (e.g., *"Explain Unit 1 of my BCA Python syllabus in Hinglish"*), **Short & Detailed Notes**, **Short & Long Exam Answers**, **20-Question MCQ Generation**, **Multi-Document Comparison**, grounded `[Source: filename, Page X]` citations distinguishing `[From Uploaded Source]` vs `[Supplementary Outside Knowledge]`, and persistent unit progress tracking (`config/study_progress.json`).

## Quick Start
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Launch SILENT V2 Holographic Command Center
python main.py

# 3. Run automated verification suites
python test_holographic_command_center_v2.py -v
```

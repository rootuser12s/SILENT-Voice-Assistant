# SILENT V2 — Final Changelog

## 1. Exact Reference Image 1 GUI Restoration (`ui.py`, `core/offscreen_renderer.py`, `gui/`)
- Replaced the 3-column opaque `QFrame#HudCard` layout and vertical stacking of `_BrainVisual`, `_EyeRippleVisual`, and `_FemaleAvatarVisual` (which caused the visual mismatch shown in Reference Image 2) with direct full-window painting of `HolographicSceneCompositor.render_frame(dashboard=self)` inside `HybridBrainDashboard.paintEvent`.
- Implemented `_configure_reference_canvas_overlay()` and `_layout_holographic_controls()` in `HybridBrainDashboard` (`resizeEvent`) so all interactive controls (`Chat`, `Settings`, `Memory`, `Tools`, `About`, `Type a message...`, `Send`, `📎 Attach`, `📚 Study`, `Mic ON/OFF`, `Mute`, `Sleep`, `Mic Settings`, `Voice Options` combo & volume slider, `Screenshot`, `Open App`, `Shutdown`, `Restart`, `☁ Providers / API`, `Minimize`, `Maximize`, `Close`) sit at exact normalized Reference Image 1 coordinates (`1672x941`) with transparent holographic styling.
- Defaulted Voice Options display to `Female (Natural)` (`Kore`) matching Reference Image 1 while preserving all configured voices (`Kore`, `Aoede`, `Leda`, `Zephyr`, `Charon`, `Puck`, `Fenrir`, `Orus`).

## 2. Facial Illumination, Avatar Lipsync, Eye Scanning, Brain Rotation & Electric Sparks (`core/avatar_face_engine.py`, `core/offscreen_renderer.py`)
- Upgraded `FemaleAvatarController` (`core/avatar_face_engine.py`) with animated cyan/blue facial contour illumination, cheek circuit and earpiece glow, natural single/double eyelid blinking, subtle head movement, and C-infinity smooth parametric mouth visemes driven by real TTS PCM formant analysis (`_pcm_visemes`).
- Upgraded `EyeRippleEngine` (`core/avatar_face_engine.py`) to preserve `assets/eyes_hologram.webp` (`938x404`) and apply gentle water-ripple wave displacement plus subtle holographic scanning light movement.
- Upgraded `HolographicSceneCompositor` (`core/offscreen_renderer.py`) with continuous 360° 3D rotational brain parallax (`_render_rotating_brain_patch`), connected neural pathways, 44 pulsing synaptic nodes, perimeter electrical arcs, controlled avatar/platform electric sparks, rising floating energy particles with light trails, and Reactor Core expanding energy waves.

## 3. Multi-Provider AI & API Management (`core/api_manager.py`, `APIManagerOverlay` in `ui.py`)
- Added `APIManager` (`core/api_manager.py`) and `APIManagerOverlay` (`ui.py`) supporting Google Gemini (default), OpenAI, Anthropic Claude, DeepSeek, Ollama / Local Models, and Custom OpenAI-compatible endpoints.
- Added runtime provider creation, removal, key masking (`mask_key`), connection testing (`test_connection`), active provider switching (`set_active_provider`), dynamic `"Powered by <Provider>"` badge updates, and strict vision-model vs text-only guardrails (`supports_vision`).

## 4. Document & Image Understanding + Dedicated Study Mode (`core/document_engine.py`, `core/study_mode.py`, `StudyModeOverlay` in `ui.py`, `actions/study_assistant.py`)
- Added `DocumentEngine` (`core/document_engine.py`) for ingesting PDF, DOCX, PPTX, TXT/MD, and Images (`PNG`/`JPG`/`JPEG`/`WEBP`) with page/section chunking, syllabus Unit/Subject extraction, TF-IDF search, and multi-document comparison.
- Added `StudyModeManager` (`core/study_mode.py`), `StudyModeOverlay` (`ui.py`), and `actions/study_assistant.py` supporting English and Hinglish unit explanations, Short & Detailed Notes, Short & Long Exam Answers, 20-question MCQ generation, multi-turn Q&A with `[From Uploaded Source]` vs `[Supplementary Outside Knowledge]` attribution, and persistent study progress tracking.

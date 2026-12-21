# SILENT V2 — Professional Command Center GUI redesign

This release changes the visible GUI only. Existing voice/audio, Gemini, memory, task execution, phone remote-control, plugin and safety backend code was left unchanged.

## Visual changes
- Replaced the prior visible app header/footer and dashboard composition with one full command-center layout based on the supplied reference screenshot.
- Added a compact top bar with SILENT V2 identity, real application state, settings/control drawers, theme, brain, audio, voice and API setup shortcuts, phone pairing, clock and window controls.
- Added left-side System Status, AI Features and Phone Connection cards.
- Added the reference-cropped detailed blue brain stage as an asset, plus animated binary rain, individually pulsing neural sparks, proximity links and energy rings.
- Added a live waveform that reacts to the existing microphone amplitude and changes visual treatment with listening/speaking state; microphone button stays connected to the existing mute action.
- Added a right-side chat panel with message bubbles and a send box routed through the existing `on_text_command` callback.
- Added bottom memory, voice, neural sparks, binary rain, animation and empathy controls.
- Visual toggle preferences are saved in the existing config without replacing other settings.
- Settings and controls buttons now toggle their drawers and reset their selected states when the other drawer opens.
- Added window minimize/maximize/close buttons to the dashboard.

## Performance and accuracy
- Low-CPU animation remains the default (50 ms / about 20 FPS); smooth mode uses a 33 ms timer when selected in config.
- Spark count and drawing loops are bounded; system metrics refresh every 1.5–2.5 seconds, not every animation frame.
- The phone panel does not claim incoming calls or SMS are connected. It reflects the existing remote pairing callback only; Android/iPhone call/SMS notification bridging remains a separate capability and was not added in this GUI-only change.
- App RAM shown is measured process RSS; the 1 GB display is a target reference, not an enforced hard memory cap.

## Changed files
- `ui.py`
- `assets/brain_command_center.webp` (cropped from the user-provided design reference)
- `TEST_WINDOWS.bat` (runs the new GUI static regression check)
- `test_professional_dashboard_gui.py`

No voice, audio, Gemini, task, memory or action implementation modules were intentionally changed.

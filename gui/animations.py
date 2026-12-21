"""
gui/animations.py — Animated Holographic Visual Widgets for SILENT V2.

Exposes:
  - BrainVisualWidget: 360-degree rotating holographic brain with sparks & orbital rings
  - EyeRippleVisualWidget: Preserved eye artwork with gentle water-ripple wave displacement
  - FemaleAvatarVisualWidget: Central female AI avatar with natural blinking, breathing & speech-synchronized lipsync
  - ReactorCoreVisualWidget: Rotating circular reactor core with energy pulses & telemetry bars
  - NeuralWaveformWidget: Real microphone & playback audio spectrum waveform
"""
from ui import (
    _BrainVisual as BrainVisualWidget,
    _EyeRippleVisual as EyeRippleVisualWidget,
    _FemaleAvatarVisual as FemaleAvatarVisualWidget,
    _NeuralWaveform as NeuralWaveformWidget,
    _ReactorCoreVisual as ReactorCoreVisualWidget,
)

__all__ = [
    "BrainVisualWidget",
    "EyeRippleVisualWidget",
    "FemaleAvatarVisualWidget",
    "NeuralWaveformWidget",
    "ReactorCoreVisualWidget",
]

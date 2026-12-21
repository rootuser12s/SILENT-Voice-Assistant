"""
gui/__init__.py — Modular GUI package for SILENT V2 Holographic Command Center.

Exports the single unified Holographic Command Center interface (`HolographicCommandCenter`,
`SilentV2UI`, `MainWindow`) and visual/panel sub-modules without any legacy GUI switching.
"""
from ui import (
    APP_VERSION,
    C,
    HolographicCommandCenter,
    HybridBrainDashboard,
    JarvisUI,
    MainWindow,
    SilentV2UI,
    apply_ui_accent,
    current_palette,
    retheme_all_widgets,
)
from gui.animations import (
    BrainVisualWidget,
    EyeRippleVisualWidget,
    FemaleAvatarVisualWidget,
    NeuralWaveformWidget,
    ReactorCoreVisualWidget,
)
from gui.panels import DraggableHolographicCard
from gui.overlays import (
    AboutSilentOverlay,
    AudioDeviceOverlay,
    BrainHUDOverlay,
    ConfirmBanner,
    CustomizeOverlay,
    MemoryOverlay,
    PluginManagerOverlay,
    PluginSettingsOverlay,
    QuickOpenAppOverlay,
    APIManagerOverlay,
    StudyModeOverlay,
    AppConnectionsOverlay,
    PersonalityVoiceOverlay,
    RemoteKeyOverlay,
    SetupOverlay,
    ToolsManagerOverlay,
    VoiceSettingsOverlay,
)

__all__ = [
    "APP_VERSION",
    "C",
    "HolographicCommandCenter",
    "HybridBrainDashboard",
    "JarvisUI",
    "SilentV2UI",
    "MainWindow",
    "apply_ui_accent",
    "current_palette",
    "retheme_all_widgets",
    "BrainVisualWidget",
    "EyeRippleVisualWidget",
    "FemaleAvatarVisualWidget",
    "NeuralWaveformWidget",
    "ReactorCoreVisualWidget",
    "DraggableHolographicCard",
    "AboutSilentOverlay",
    "AudioDeviceOverlay",
    "BrainHUDOverlay",
    "ConfirmBanner",
    "CustomizeOverlay",
    "MemoryOverlay",
    "PluginManagerOverlay",
    "PluginSettingsOverlay",
    "QuickOpenAppOverlay",
    "RemoteKeyOverlay",
    "SetupOverlay",
    "ToolsManagerOverlay",
    "VoiceSettingsOverlay",
]

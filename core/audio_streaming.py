"""Small, dependency-light helpers for microphone audio sent to Gemini Live."""
from __future__ import annotations

import numpy as np

TARGET_SAMPLE_RATE = 16000


def pcm16_mono_to_target(samples, source_rate: int, target_rate: int = TARGET_SAMPLE_RATE) -> bytes:
    """Convert mono int16 microphone samples to little-endian PCM at target_rate.

    Input may be a sounddevice callback array (frames, channels) or a 1-D array.
    A linear interpolation resampler is used to avoid an optional SciPy dependency.
    The short callback blocks are intentionally kept independent to bound latency.
    """
    if source_rate <= 0 or target_rate <= 0:
        raise ValueError("sample rates must be positive")
    arr = np.asarray(samples)
    if arr.size == 0:
        return b""
    if arr.ndim > 1:
        arr = arr[:, 0]
    arr = np.asarray(arr, dtype=np.int16).reshape(-1)
    if source_rate == target_rate:
        return arr.astype("<i2", copy=False).tobytes()
    out_len = max(1, int(round(arr.size * target_rate / source_rate)))
    old_x = np.arange(arr.size, dtype=np.float64)
    new_x = np.linspace(0.0, max(0, arr.size - 1), num=out_len, dtype=np.float64)
    converted = np.interp(new_x, old_x, arr.astype(np.float64))
    return np.clip(np.rint(converted), -32768, 32767).astype("<i2").tobytes()

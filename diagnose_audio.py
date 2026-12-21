"""Local microphone diagnostic for Windows. Records no files and sends no audio."""
from __future__ import annotations

import sys
import time

try:
    import numpy as np
    import sounddevice as sd
except Exception as exc:
    print(f"Audio diagnostic could not import dependencies: {exc}")
    raise SystemExit(1)

print("SILENT V2 microphone diagnostic")
print("This test records 3 seconds into memory only; it does not save or upload audio.\n")
try:
    devices = sd.query_devices()
except Exception as exc:
    print(f"Could not enumerate audio devices: {exc}")
    raise SystemExit(1)

inputs = []
for idx, dev in enumerate(devices):
    try:
        if int(dev.get("max_input_channels", 0)) > 0:
            inputs.append((idx, dev))
            print(f"[{idx}] {dev.get('name', 'Unnamed')} | inputs={dev.get('max_input_channels')} | rate={dev.get('default_samplerate')}")
    except Exception:
        pass

if not inputs:
    print("No microphone input device was reported by the operating system.")
    raise SystemExit(2)

try:
    default_input = sd.default.device[0]
except Exception:
    default_input = None
print(f"\nSystem default input device: {default_input}")

rates = [16000]
try:
    if default_input is not None:
        dev = sd.query_devices(default_input)
        default_rate = int(float(dev.get("default_samplerate", 0)))
        if default_rate and default_rate not in rates:
            rates.append(default_rate)
except Exception:
    pass

last_error = None
for rate in rates:
    try:
        print(f"\nRecording 3 seconds at {rate} Hz. Speak normally...")
        recording = sd.rec(int(rate * 3), samplerate=rate, channels=1, dtype="int16", blocking=True)
        samples = recording.astype(np.float32).reshape(-1)
        rms = float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0
        peak = float(np.max(np.abs(samples))) if samples.size else 0.0
        print(f"Input RMS: {rms:.1f} | Peak: {peak:.0f} / 32767")
        if peak < 100 or rms < 20:
            print("RESULT: Device opened, but almost no sound was captured. Check Windows microphone privacy, input volume, mute switch, and the selected device in SILENT V2 Settings > Audio.")
            raise SystemExit(3)
        print("RESULT: Microphone signal detected. If SILENT V2 still does not answer, the next checks are Gemini API/network/session errors and the app's mute state.")
        raise SystemExit(0)
    except SystemExit:
        raise
    except Exception as exc:
        last_error = exc
        print(f"Could not record at {rate} Hz: {exc}")

print(f"RESULT: Microphone test failed. Last error: {last_error}")
print("Check Windows Settings > Privacy & security > Microphone, then select the correct input device in SILENT V2 Settings > Audio.")
raise SystemExit(4)

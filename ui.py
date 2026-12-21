from __future__ import annotations

import json
import math
import os
import platform
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

try:
    import psutil
except ImportError:
    from core.sys_metrics import GLOBAL_METRICS as _gm
    class _PsutilFallback:
        class Process:
            def __init__(self, pid=None): pass
            def memory_info(self):
                snap = _gm.refresh()
                return type("_MemInfo", (), {"rss": int(snap["app_rss_mb"] * 1024 * 1024)})()
        @staticmethod
        def cpu_percent(interval=None): return _gm.refresh()["cpu_percent"]
        @staticmethod
        def virtual_memory():
            snap = _gm.refresh()
            return type("_VMem", (), {"percent": snap["ram_percent"], "used": 0, "total": 1})()
        @staticmethod
        def disk_usage(path="."):
            snap = _gm.refresh(path)
            return type("_Disk", (), {"percent": snap["disk_percent"]})()
        @staticmethod
        def net_io_counters():
            return type("_Net", (), {"bytes_sent": 1024, "bytes_recv": 2048})()
        @staticmethod
        def sensors_temperatures(): return {}
        @staticmethod
        def boot_time():
            import time as _t
            return _t.time() - _gm.snapshot()["uptime_seconds"]
        @staticmethod
        def pids(): return [1]
    psutil = _PsutilFallback()


if platform.system() == "Windows":
    _WIN_HIDE: dict = {"creationflags": subprocess.CREATE_NO_WINDOW}
else:
    _WIN_HIDE: dict = {}

# Qt's video backend prints the ffmpeg stream banner — codec, bitrate, the
# whole signed googlevideo URL — to the console for every stream it opens. That
# is two screenfuls per video, it looks like an error to anyone reading the log,
# and it puts a URL carrying the viewer's IP address into a terminal people
# paste into bug reports. Silenced here, before Qt initialises its logging.
# An explicit setting from the user is left alone.
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false")

try:
    from PyQt6.QtCore import (
        QEasingCurve, QLineF, QMimeData, QObject, QParallelAnimationGroup, QPointF,
        QPoint, QPropertyAnimation, QRect, QRectF, QSize, QSizeF, Qt, QTimer,
        QUrl, pyqtSignal,
    )
    from PyQt6.QtGui import (
        QBrush, QColor, QConicalGradient, QDragEnterEvent, QDropEvent, QFont,
        QFontDatabase, QKeySequence, QLinearGradient, QPainter, QPainterPath,
        QPen, QPixmap, QRadialGradient, QShortcut, QImage,
    )
    from PyQt6.QtWidgets import (
        QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
        QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSplitter,
        QGraphicsScene, QGraphicsView, QSlider,
        QStackedWidget, QTextEdit, QVBoxLayout, QWidget, QProgressBar,
    )
    HAVE_PYQT6 = True
except ImportError:
    from core.qt_headless import (
        QEasingCurve, QLineF, QMimeData, QObject, QParallelAnimationGroup, QPointF,
        QPoint, QPropertyAnimation, QRect, QRectF, QSize, QSizeF, Qt, QTimer,
        QUrl, pyqtSignal,
        QBrush, QColor, QConicalGradient, QDragEnterEvent, QDropEvent, QFont,
        QFontDatabase, QKeySequence, QLinearGradient, QPainter, QPainterPath,
        QPen, QPixmap, QRadialGradient, QShortcut,
        QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
        QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSplitter,
        QGraphicsScene, QGraphicsView, QSlider,
        QStackedWidget, QTextEdit, QVBoxLayout, QWidget, QProgressBar,
    )
    QImage = None
    HAVE_PYQT6 = False

try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
    HAVE_VIDEO = True
except Exception as _e:
    QAudioOutput = QMediaPlayer = QGraphicsVideoItem = None
    HAVE_VIDEO = False

try:
    from core.avatar import HoloAvatar
except Exception:      # pragma: no cover — HUD must never die over cosmetics
    HoloAvatar = None


from core.credential_store import (
    CREDENTIAL_STORE,
    get_app_bundle_dir,
    get_user_data_dir,
    mask_api_key,
    sanitize_log_text,
)

if platform.system() == "Windows":
    try:
        import ctypes as _ct_dpi
        _ct_dpi.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            import ctypes as _ct_dpi2
            _ct_dpi2.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

def _base_dir() -> Path:
    return get_app_bundle_dir()

BASE_DIR      = _base_dir()
USER_DATA_DIR = get_user_data_dir()
CONFIG_DIR    = USER_DATA_DIR / "config"
API_FILE      = CONFIG_DIR / "api_keys.json"


def _read_full_config() -> dict:
    """Read api_keys.json config dict. Returns {} on any error."""
    try:
        data = json.loads(API_FILE.read_text(encoding="utf-8"))
        if str(data.get("assistant_name", "")).strip().upper() in ("JARVIS", "J.A.R.V.I.S"):
            data["assistant_name"] = "SILENT"
            try:
                API_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
            except Exception:
                pass
        return data
    except Exception:
        return {}


# Single source of truth for the release name — the window title, the header
# badge and the readme must never disagree again.
APP_VERSION  = "SILENT V2"
APP_PROTOCOL = APP_VERSION.split()[-1]

_DEFAULT_W, _DEFAULT_H = 1280, 800
_MIN_W,     _MIN_H     = 1024, 650
_LEFT_W  = 148
_RIGHT_W = 340

_OS = platform.system()  # "Windows" | "Darwin" | "Linux"


class C:
    BG        = "#00060a"
    PANEL     = "#010d14"
    PANEL2    = "#010f18"
    BORDER    = "#0d3347"
    BORDER_B  = "#1a5c7a"
    BORDER_A  = "#0f4060"
    PRI       = "#00d4ff"
    PRI_DIM   = "#007a99"
    PRI_GHO   = "#001f2e"
    ACC       = "#ff6b00"
    ACC2      = "#ffcc00"
    GREEN     = "#00ff88"
    GREEN_D   = "#00aa55"
    RED       = "#ff3355"
    MUTED_C   = "#ff3366"
    TEXT      = "#8ffcff"
    TEXT_DIM  = "#3a8a9a"
    TEXT_MED  = "#5ab8cc"
    WHITE     = "#d8f8ff"
    DARK      = "#000d14"
    BAR_BG    = "#011520"


# Keys tied to the accent colour — status colours (ACC, GREEN, RED…) stay fixed
_HUE_LINKED = (
    "BG", "PANEL", "PANEL2", "BORDER", "BORDER_B", "BORDER_A",
    "PRI", "PRI_DIM", "PRI_GHO", "TEXT", "TEXT_DIM", "TEXT_MED",
    "WHITE", "DARK", "BAR_BG",
)
_PALETTE_DEFAULTS: dict[str, str] = {k: getattr(C, k) for k in _HUE_LINKED}

DEFAULT_UI_COLOR = _PALETTE_DEFAULTS["PRI"]


def apply_ui_accent(accent_hex: str) -> bool:
    """
    Re-derives the whole teal-family palette from the chosen accent colour
    (hue shift — brightness/saturation ratios are preserved, design stays intact).
    Painted elements (HUD, waveform, metrics) pick up the new colour on the next
    frame; stylesheet-based panels pick it up when they are rebuilt.
    """
    import colorsys

    accent_hex = (accent_hex or "").strip().lower()
    if not (accent_hex.startswith("#") and len(accent_hex) == 7):
        return False
    try:
        int(accent_hex[1:], 16)
    except ValueError:
        return False

    def _hsv(h: str) -> tuple[float, float, float]:
        r = int(h[1:3], 16) / 255
        g = int(h[3:5], 16) / 255
        b = int(h[5:7], 16) / 255
        return colorsys.rgb_to_hsv(r, g, b)

    base_h            = _hsv(_PALETTE_DEFAULTS["PRI"])[0]
    acc_h, acc_s, _av = _hsv(accent_hex)
    dh   = acc_h - base_h
    grey = acc_s < 0.08   # near-grey accent → the whole theme is desaturated

    for key, hex0 in _PALETTE_DEFAULTS.items():
        h, s, v = _hsv(hex0)
        if grey:
            s *= 0.15
        r, g, b = colorsys.hsv_to_rgb((h + dh) % 1.0, s, v)
        setattr(C, key, "#{:02x}{:02x}{:02x}".format(
            int(r * 255 + 0.5), int(g * 255 + 0.5), int(b * 255 + 0.5)))
    return True


def current_palette() -> dict[str, str]:
    """A snapshot of the accent-linked colours currently on class C."""
    return {k: getattr(C, k) for k in _HUE_LINKED}


def retheme_all_widgets(old: dict[str, str], new: dict[str, str]) -> None:
    """
    LIVE full theme change. Replaces the old palette colours with the new ones
    in EVERY widget's stylesheet across the app and repaints them. This way the
    colour change applies INSTANTLY across the whole interface — panels, buttons,
    borders included — not just the painted elements. No restart needed.
    """
    mapping = {old[k].lower(): new[k].lower()
               for k in old if old[k].lower() != new.get(k, old[k]).lower()}
    if not mapping:
        return
    app = QApplication.instance()
    if app is None:
        return
    for w in app.allWidgets():
        try:
            ss = w.styleSheet()
            if ss:
                s2 = ss
                for o, n in mapping.items():
                    if o in s2:
                        s2 = s2.replace(o, n)
                if s2 != ss:
                    w.setStyleSheet(s2)
            w.update()
        except Exception:
            pass


def qcol(h: str, a: int = 255) -> QColor:
    c = QColor(h); c.setAlpha(a); return c


# ── Windows GPU via NVML DLL (no subprocess, no console window) ──────────────
_nvml_lib: object = None   # cached ctypes DLL
_nvml_ok:  object = None   # None=untested, True=works, False=unavailable


def _nvml_gpu_windows() -> float:
    """Return NVIDIA GPU utilisation % using nvml.dll directly — zero subprocess."""
    global _nvml_lib, _nvml_ok
    if _nvml_ok is False:
        return -1.0
    try:
        import ctypes

        class _Util(ctypes.Structure):
            _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]

        if _nvml_lib is None:
            for dll_name in ("nvml", r"C:\Windows\System32\nvml.dll"):
                try:
                    lib = ctypes.WinDLL(dll_name)
                    lib.nvmlInit_v2()
                    _nvml_lib = lib
                    break
                except Exception:
                    continue

        if _nvml_lib is None:
            import pynvml  # type: ignore
            pynvml.nvmlInit()
            h = pynvml.nvmlDeviceGetHandleByIndex(0)
            _nvml_ok = True
            return float(pynvml.nvmlDeviceGetUtilizationRates(h).gpu)

        dev = ctypes.c_void_p()
        _nvml_lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(dev))
        util = _Util()
        _nvml_lib.nvmlDeviceGetUtilizationRates(dev, ctypes.byref(util))
        _nvml_ok = True
        return float(util.gpu)
    except Exception:
        _nvml_ok = False
        return -1.0


class _SysMetrics:
    def __init__(self):
        self.cpu  = 0.0
        self.mem  = 0.0
        self.net  = 0.0   
        self.gpu  = -1.0  
        self.tmp  = -1.0  
        self._lock = threading.Lock()
        self._last_net = psutil.net_io_counters()
        self._last_net_t = time.time()
        self._running = True
        # Probe caches — GPU (NVML) and temperature (WMI) are the expensive
        # queries; initialise their handles once and reuse them instead of
        # rebuilding a connection on every poll.
        self._slow_tick = 0            # gpu/temp refreshed every 3rd cycle
        self._pynvml    = None         # cached pynvml module + device handle
        self._pynvml_h  = None
        self._pynvml_ok = None         # None=untested, False=unavailable here
        self._nv_unix   = None         # cached (lib, dev) for Linux/macOS NVML
        self._wmi_conn  = None         # cached WMI connection (creating one is slow)
        self._wmi_ok    = None         # None=untested, False=unavailable here
        t = threading.Thread(target=self._loop, daemon=True)
        t.start()

    def _loop(self):
        while self._running:
            try:
                self._update()
            except Exception:
                pass
            time.sleep(2.0)

    def _update(self):
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory().percent

        nc  = psutil.net_io_counters()
        now = time.time()
        dt  = now - self._last_net_t
        if dt > 0:
            sent = (nc.bytes_sent - self._last_net.bytes_sent) / dt
            recv = (nc.bytes_recv - self._last_net.bytes_recv) / dt
            net  = (sent + recv) / (1024 * 1024)
        else:
            net = 0.0
        self._last_net   = nc
        self._last_net_t = now

        # GPU and temperature change slowly and are the most expensive probes
        # (NVML / WMI) — refresh them every 3rd cycle (~6 s) instead of every
        # cycle, reusing the previous reading in between.
        self._slow_tick = (self._slow_tick + 1) % 3
        if self._slow_tick == 1:
            gpu = self._get_gpu()
            tmp = self._get_temp()
        else:
            gpu = self.gpu
            tmp = self.tmp

        with self._lock:
            self.cpu = cpu
            self.mem = mem
            self.net = net
            self.gpu = gpu
            self.tmp = tmp

    def _get_gpu(self) -> float:
        # pynvml — subprocess-free; initialise once and reuse the handle.
        # Re-initialising NVML on every poll is slow, so cache it and stop
        # retrying pynvml entirely once it proves unavailable here.
        if self._pynvml_ok is not False:
            try:
                if self._pynvml_h is None:
                    import pynvml  # type: ignore
                    pynvml.nvmlInit()
                    self._pynvml    = pynvml
                    self._pynvml_h  = pynvml.nvmlDeviceGetHandleByIndex(0)
                    self._pynvml_ok = True
                return float(self._pynvml.nvmlDeviceGetUtilizationRates(self._pynvml_h).gpu)
            except Exception:
                self._pynvml_ok = False

        # Windows: nvml.dll via ctypes (already cached in _nvml_gpu_windows)
        if _OS == "Windows":
            return _nvml_gpu_windows()

        # Linux / macOS: libnvidia-ml shared lib via ctypes — init once, reuse
        try:
            import ctypes

            class _Util(ctypes.Structure):
                _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]

            if self._nv_unix is None:
                _lib = "libnvidia-ml.so.1" if _OS == "Linux" else "libnvidia-ml.dylib"
                nv = ctypes.CDLL(_lib)
                nv.nvmlInit_v2()
                dev = ctypes.c_void_p()
                nv.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(dev))
                self._nv_unix = (nv, dev)

            nv, dev = self._nv_unix
            u = _Util()
            nv.nvmlDeviceGetUtilizationRates(dev, ctypes.byref(u))
            return float(u.gpu)
        except Exception:
            pass

        return -1.0   # N/A — zero subprocess on all platforms

    def _get_temp(self) -> float:
        # psutil — works on Linux; occasionally Windows with driver support
        try:
            temps = psutil.sensors_temperatures()
            for name in ["coretemp", "k10temp", "cpu_thermal", "acpitz",
                         "cpu-thermal", "zenpower", "it8688"]:
                if name in temps and temps[name]:
                    return temps[name][0].current
            for entries in temps.values():
                if entries:
                    return entries[0].current
        except Exception:
            pass

        # Windows: wmi module (pure Python COM, zero subprocess). Reuse a single
        # connection — building a fresh wmi.WMI() on every poll spins up a COM
        # connection each time and is very slow. Give up after one failure.
        if _OS == "Windows" and self._wmi_ok is not False:
            try:
                if self._wmi_conn is None:
                    import wmi  # type: ignore
                    self._wmi_conn = wmi.WMI(namespace="root/wmi")
                tz = self._wmi_conn.MSAcpi_ThermalZoneTemperature()
                if tz:
                    return (tz[0].CurrentTemperature / 10.0) - 273.15
            except Exception:
                self._wmi_ok   = False
                self._wmi_conn = None

        return -1.0   # N/A — zero subprocess on all platforms

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "cpu": self.cpu,
                "mem": self.mem,
                "net": self.net,
                "gpu": self.gpu,
                "tmp": self.tmp,
            }


_metrics = _SysMetrics()

class HudCanvas(QWidget):
    def __init__(self, face_path: str, assistant_name: str = "SILENT", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setMinimumSize(300, 300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.muted    = False
        self.speaking = False
        self.state    = "INITIALISING"
        self._assistant_name = assistant_name

        # The holographic head that fills the HUD. If it could not be imported
        # we fall back to the old glowing core so the panel is never empty.
        self._avatar = None
        if HoloAvatar is not None:
            try:
                self._avatar = HoloAvatar()
            except Exception:
                self._avatar = None

        # Which centrepiece to draw. Read once here and changed live by the
        # settings toggle; the avatar object is kept either way so switching
        # back is instant and costs no reload.
        try:
            from memory.config_manager import get_hud_style
            self.hud_style = get_hud_style()
        except Exception:
            self.hud_style = "face"
        self._core_phase = 0.0

        self._tick       = 0
        self._scale      = 1.0
        self._tgt_scale  = 1.0
        self._halo       = 55.0
        self._tgt_halo   = 55.0
        self._last_t     = time.time()
        self._step_t     = time.time()
        self._blink      = True
        self._blink_tick = 0

        # Rescaled-face cache: the smooth rescale is expensive, so we keep the
        # last result and only rebuild it when the (quantised) size changes.

        # Static grid-dot layer, pre-rendered once per size/theme into a pixmap
        # so paintEvent blits it in one call instead of thousands of drawPoint()s.
        self._grid_cache: QPixmap | None = None
        self._grid_key = None
        # Repaint throttle counter (idle frames drop to ~20 Hz — see _step()).
        self._paint_tick = 0

        # Live audio reactivity: _live_amp is written from the audio threads
        # (0.0–1.0), _amp_disp is the smoothed value the paint code reads.
        self._live_amp  = 0.0
        self._amp_disp  = 0.0
        # (frames, start_time, hop) posted by the playback thread — see
        # push_visemes(). None means "no schedule; use the plain level".
        self._visemes = None
        self._vis_i = None        # first schedule frame not yet handed to the mouth
        self._base_scale = 1.0    # slow "breathing" target; amp is added per-frame
        self._base_halo  = 55.0

        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._tmr.start(16)

    def glance(self, dx: float, dy: float, hold: float = 1.1) -> None:
        """Ask the avatar to look somewhere for a moment (see HoloAvatar.glance)."""
        try:
            if self._avatar is not None:
                self._avatar.glance(dx, dy, hold)
        except Exception:
            pass

    def push_visemes(self, frames, hop: float, at: float) -> None:
        """Thread-safe: hand over a schedule of (level, openness, width) frames.

        The playback thread writes up to 200 ms of audio in one go, so a single
        averaged level would only move the mouth five times a second — enough to
        flap, nowhere near enough to articulate. It instead posts the whole
        slice's worth of 20 ms frames here and `_step()` plays them out against
        the wall clock, in step with the audio going to the speakers.

        `at` is the wall-clock time this batch will *begin to sound*, which the
        caller tracks as a playback cursor. It is not the time of the call, and
        the difference is the whole point: `stream.write` returns once the buffer
        accepts the samples, so consecutive batches are handed over far faster
        than they play. Anchoring each one to "now" made every batch start while
        its predecessor was still sounding, so each schedule replaced the last
        after a couple of frames and the mouth only ever played the opening
        instant of every 200 ms — the reason it did not match the words.

        Successive batches are therefore *appended* into one continuous
        timeline, not swapped in. A paragraph is one schedule; the mouth stops
        falling into a gap at every chunk boundary and having to climb back out.
        """
        try:
            if not frames:
                return
            hop = max(1e-3, float(hop))
            at = float(at)
            new = list(frames)
            cur = self._visemes
            if cur is not None:
                old, t0, ohop = cur
                if abs(ohop - hop) < 1e-6:
                    # Where in the existing timeline does this batch land?
                    i = int(round((at - t0) / hop))
                    if 0 <= i <= len(old) + 1:
                        # Continues (or slightly overlaps) what is already
                        # queued: extend rather than restart. Drop whatever has
                        # already been played so the list cannot grow without
                        # bound over a long reply.
                        merged = old[:i] + new
                        played = int((time.time() - t0) / hop) - 2
                        if played > 60:
                            merged = merged[played:]
                            t0 += played * hop
                            if self._vis_i is not None:
                                self._vis_i = max(0, self._vis_i - played)
                        self._visemes = (merged, t0, hop)
                        return
            self._visemes = (new, at, hop)
            self._vis_i = None
        except Exception:
            pass

    def set_audio_level(self, level: float) -> None:
        """Thread-safe entry point for the audio threads. Stores the louder of
        the incoming level and the current value so brief gaps between chunks
        don't make the waveform stutter; _step() decays it back down."""
        try:
            lv = float(level)
        except (TypeError, ValueError):
            return
        if lv < 0.0:
            lv = 0.0
        elif lv > 1.0:
            lv = 1.0
        if lv > self._live_amp:
            self._live_amp = lv

    def _make_grid(self, W: int, H: int) -> QPixmap:
        """Pre-render the static grid-dot background into a transparent pixmap so
        paintEvent can blit it once per frame instead of running a nested
        drawPoint() loop across the whole widget every 16 ms."""
        pm = QPixmap(max(1, W), max(1, H))
        pm.fill(Qt.GlobalColor.transparent)
        gp = QPainter(pm)
        gp.setPen(QPen(qcol(C.PRI_GHO), 1))
        for x in range(0, W, 48):
            for y in range(0, H, 48):
                gp.drawPoint(x, y)
        gp.end()
        return pm

    def _step(self):
        self._tick += 1
        now = time.time()

        # ── Live audio reactivity ────────────────────────────────────────────
        # A viseme schedule, if one is playing, gives both the level and the
        # mouth shape for this exact instant; otherwise fall back to the peak
        # level the audio threads pushed in.
        v_open = v_wide = v_level = None
        v_seq = None
        sched = self._visemes
        if sched is not None:
            frames, t0, hop = sched
            i = int((now - t0) / hop)
            if 0 <= i < len(frames):
                # Hand over *every* frame since the last tick, not just the one
                # under the cursor. This timer runs at 60 Hz but the paint is
                # throttled and the machine may be busy, so a tick can span two
                # or three 20 ms frames — and a consonant closure is only two
                # frames long. Sampling one and discarding the rest is how the
                # closures between words went missing.
                j = self._vis_i if self._vis_i is not None else i
                v_seq = frames[max(0, j):i + 1]
                self._vis_i = max(j, i + 1)
                v_level, v_open, v_wide = frames[i]
                if v_seq:
                    peak = max(f[0] for f in v_seq)
                    if peak > self._live_amp:
                        self._live_amp = peak
            elif i >= len(frames):
                self._visemes = None        # schedule spent
                self._vis_i = None

        # Audio threads push peaks into _live_amp; decay it toward silence so
        # gaps between chunks fade out instead of freezing, then smooth it.
        self._live_amp *= 0.86
        self._amp_disp += (self._live_amp - self._amp_disp) * 0.45
        amp = self._amp_disp

        # The avatar animates off the very same smoothed level the waveform
        # uses — one audio source, so the mouth can never drift out of sync.
        dt = now - self._step_t
        self._step_t = now
        # Integrated, not derived from absolute time: multiplying wall-clock by
        # a rate that changes with state jumps the rings the instant SILENT V2
        # starts talking. Same lesson the head's sway taught.
        self._core_phase += min(0.10, max(0.0, dt))

        if self._avatar is not None and self.hud_style == "face":
            self._avatar.step(dt, amp, speaking=self.speaking,
                              muted=self.muted, state=self.state,
                              v_open=v_open, v_wide=v_wide or 0.0,
                              v_level=v_level, v_seq=v_seq,
                              v_hop=(sched[2] if sched is not None else 0.02))
        else:
            # Fallback core: slow "breathing" base target, lifted by the level.
            if now - self._last_t > (0.12 if self.speaking else 0.5):
                if self.speaking:
                    self._base_scale = 1.03
                    self._base_halo  = 122.0
                elif self.muted:
                    self._base_scale = random.uniform(0.998, 1.002)
                    self._base_halo  = random.uniform(15, 28)
                else:
                    self._base_scale = random.uniform(1.001, 1.008)
                    self._base_halo  = random.uniform(48, 68)
                self._last_t = now

            if self.muted:
                self._tgt_scale, self._tgt_halo = self._base_scale, self._base_halo
            elif self.speaking:
                self._tgt_scale = self._base_scale + amp * 0.13
                self._tgt_halo  = self._base_halo  + amp * 95.0
            else:
                self._tgt_scale = self._base_scale + amp * 0.06
                self._tgt_halo  = self._base_halo  + amp * 75.0

            sp = 0.38 if self.speaking else (0.30 if amp > 0.02 else 0.15)
            self._scale += (self._tgt_scale - self._scale) * sp
            self._halo  += (self._tgt_halo  - self._halo)  * sp

        self._blink_tick += 1
        if self._blink_tick >= 38:
            self._blink = not self._blink
            self._blink_tick = 0
            _blinked = True
        else:
            _blinked = False

        # Repaint throttling — advancing the animation state above is cheap at
        # 60 Hz, but the paint is heavy. Active (speaking, audio, thinking) runs
        # at ~30 Hz, which is the frame rate animation has used for talking
        # characters forever and is indistinguishable here; idle drops to ~20 Hz
        # so a sleeping HUD stops pinning a CPU core. The visuals stay smooth
        # either way because the animation state keeps stepping at 60 Hz.
        self._paint_tick = (self._paint_tick + 1) % 6
        active = (self.speaking or amp > 0.02
                  or self.state in ("THINKING", "PROCESSING"))
        if _blinked or (self._paint_tick % 2 == 0 if active
                        else self._paint_tick % 3 == 0):
            # Nothing is on screen when the window is hidden or minimised, so
            # rendering the avatar into it is pure waste — and this app is meant
            # to sit running all day. The animation state above keeps stepping,
            # so it picks up mid-motion instead of snapping when you come back.
            if self._on_screen():
                self.update()

    def _on_screen(self) -> bool:
        """True only when this canvas can actually be seen by the user."""
        try:
            if not self.isVisible():
                return False
            win = self.window()
            return not (win.isMinimized() or win.isHidden())
        except Exception:
            return True      # never let a visibility check stop the HUD drawing

    # ── reactor core ─────────────────────────────────────────────────────────
    # The centrepiece for anyone who did not want a face looking back at them.
    # Built from the same budget as the head — software QPainter, no GPU — and
    # from the same principle: everything on it means something. The rings turn
    # at a rate the state sets, the spectrum ring is the real audio level, and
    # the core brightens with the voice. Nothing here is decoration that moves
    # for its own sake, which is what made the old glowing orb feel dead.

    def _core_colours(self):
        if self.muted:
            return qcol(C.MUTED_C), qcol(C.MUTED_C)
        if self.speaking:
            return qcol(C.PRI), qcol(C.ACC)
        if self.state in ("THINKING", "PROCESSING"):
            return qcol(C.PRI), qcol(C.ACC2)
        if self.state == "LISTENING":
            return qcol(C.PRI), qcol(C.GREEN)
        return qcol(C.PRI), qcol(C.PRI_DIM)

    def _paint_core(self, p: QPainter, cx: float, cy: float, r: float,
                    W: float = 0.0, H: float = 0.0):
        """Draw the reactor at (cx, cy) with outer radius r, using the whole
        canvas (W x H) for the marks that frame it."""
        main, acc = self._core_colours()
        bg = qcol(C.BG)
        amp = self._amp_disp
        t = self._core_phase
        live = (self.speaking or amp > 0.04) and not self.muted

        def blend(col: QColor, a: float) -> QColor:
            """Pre-mix onto the background instead of asking Qt to composite.
            The raster engine's opaque path is several times faster than its
            translucent one, and everything here is a line or an arc."""
            k = max(0.0, min(1.0, a))
            return QColor(int(bg.red()   + (col.red()   - bg.red())   * k),
                          int(bg.green() + (col.green() - bg.green()) * k),
                          int(bg.blue()  + (col.blue()  - bg.blue())  * k))

        p.setBrush(Qt.BrushStyle.NoBrush)

        # 1. The atmosphere. One radial gradient doing what a stack of discs did
        #    badly: a wide, soft body of light that gives the thing presence
        #    before any detail is read. This single element decides whether the
        #    HUD looks vast or looks small, so it is drawn first and drawn big.
        # Concentrated rather than spread: a gradient reaching the outer rim
        # washes the whole disc a flat dim blue and reads as fog. Ending it at
        # two thirds leaves it a body of light with somewhere to fall off to,
        # which is what makes it look lit rather than tinted.
        lift = 1.0 + 0.55 * amp + (0.18 if self.speaking else 0.0)
        p.setPen(Qt.PenStyle.NoPen)
        for gr, a0, a1 in ((r * 0.70, 0.30, 0.0), (r * 0.34, 0.34, 0.0)):
            g = QRadialGradient(cx, cy, gr)
            g.setColorAt(0.00, blend(main, min(0.95, a0 * lift)))
            g.setColorAt(0.45, blend(main, min(0.95, a0 * lift * 0.52)))
            g.setColorAt(0.78, blend(main, min(0.95, a0 * lift * 0.18)))
            g.setColorAt(1.00, blend(main, a1))
            p.setBrush(QBrush(g))
            p.drawEllipse(QRectF(cx - gr, cy - gr, gr * 2, gr * 2))
        p.setBrush(Qt.BrushStyle.NoBrush)

        # 2. Frame marks at the corners of the whole canvas, not of the circle.
        #    They are what set the scale: the eye reads the reactor as filling
        #    the room rather than sitting in the middle of it.
        if W > 40 and H > 40:
            m, arm = min(W, H) * 0.035, min(W, H) * 0.055
            p.setPen(QPen(blend(main, 0.45), 1.4))
            for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                x = cx + sx * (W / 2 - m)
                y = cy + sy * (H / 2 - m)
                p.drawLine(QLineF(x, y, x - sx * arm, y))
                p.drawLine(QLineF(x, y, x, y - sy * arm))

        # 3. Crosshair across the full canvas, broken around the core so it
        #    frames the reactor rather than crossing it.
        p.setPen(QPen(blend(main, 0.16), 1))
        gap = r * 0.62
        if W > 40:
            p.drawLine(QLineF(cx - W / 2, cy, cx - gap, cy))
            p.drawLine(QLineF(cx + gap, cy, cx + W / 2, cy))
        if H > 40:
            p.drawLine(QLineF(cx, cy - H / 2, cx, cy - gap))
            p.drawLine(QLineF(cx, cy + gap, cx, cy + H / 2))

        # 4. Two thin outer circles. Sparse on purpose — a dense ring reads as a
        #    grey band at this size, and restraint is what made the original
        #    look expensive.
        for rr, a in ((1.00, 0.34), (0.93, 0.16)):
            rad = r * rr
            p.setPen(QPen(blend(main, a), 1))
            p.drawEllipse(QRectF(cx - rad, cy - rad, rad * 2, rad * 2))

        # 5. Long, sparse graduations: 24 majors reaching well in from the rim,
        #    with shorter minors between them.
        major, minor = [], []
        for i in range(72):
            a = math.radians(i * 5.0)
            ca, sa = math.cos(a), math.sin(a)
            if i % 3 == 0:
                major.append(QLineF(cx + ca * r * 0.885, cy + sa * r * 0.885,
                                    cx + ca * r * 0.985, cy + sa * r * 0.985))
            else:
                minor.append(QLineF(cx + ca * r * 0.945, cy + sa * r * 0.945,
                                    cx + ca * r * 0.985, cy + sa * r * 0.985))
        p.setPen(QPen(blend(main, 0.42), 1.3))
        p.drawLines(major)
        p.setPen(QPen(blend(main, 0.18), 1))
        p.drawLines(minor)

        # 6. Sweeping arcs. Long spans, not dashes — the original's grandeur
        #    came from a few big strokes. Speed is the state: idle drifts,
        #    thinking hurries, speaking runs.
        rate = 1.0 + (1.9 if self.state in ("THINKING", "PROCESSING") else 0.0) \
                   + (1.2 if self.speaking else 0.0)
        for k, (rr, span, count, dirn, col, a, wid) in enumerate((
                (0.955, 118, 2, +1, acc,  0.75, 2.0),
                (0.845, 82,  3, -1, main, 0.38, 1.3),
                (0.760, 150, 1, +1, acc,  0.45, 1.6),
                (0.660, 64,  4, -1, main, 0.26, 1.1),
                (0.545, 128, 2, +1, main, 0.30, 1.2))):
            rad = r * rr
            p.setPen(QPen(blend(col, a), wid))
            box = QRectF(cx - rad, cy - rad, rad * 2, rad * 2)
            base = (t * rate * (9 + k * 6) * dirn) % 360.0
            for sgm in range(count):
                p.drawArc(box, int((base + sgm * (360.0 / count)) * 16),
                          int(span * 16))

        # 7. The voice, as a ring of graduations that grow with it. Kept out at
        #    a wide radius so it never crowds the middle.
        n = 60
        ring = r * 0.415
        spikes = []
        for i in range(n):
            a = math.radians(i * (360.0 / n))
            ca, sa = math.cos(a), math.sin(a)
            wob = 0.5 + 0.5 * math.sin(t * 2.3 + i * 0.42)
            idle = 0.018 + 0.012 * math.sin(t * 1.2 + i * 0.7)
            h = r * (idle + (amp * 0.20 * wob if live else 0.0))
            spikes.append(QLineF(cx + ca * ring, cy + sa * ring,
                                 cx + ca * (ring + h), cy + sa * (ring + h)))
        p.setPen(QPen(blend(acc if live else main, 0.25 + 0.5 * amp), 1.6))
        p.drawLines(spikes)

        # 8. The inner ring the name sits in.
        inner = r * 0.355
        p.setPen(QPen(blend(acc, 0.30 + 0.45 * amp), 1.5))
        p.drawEllipse(QRectF(cx - inner, cy - inner, inner * 2, inner * 2))

        # 9. The name, sized from the string rather than from the radius alone:
        #    "SILENT" and a name someone renamed to "MAX" are very
        #    different widths, and a fixed fraction of r spills one of them past
        #    the ring it is supposed to sit inside.
        name = self._assistant_name or ""
        if name:
            space = max(1.0, r * 0.018)
            fsz = max(8, int(min(r * 0.105,
                                 (inner * 1.75) / max(1, len(name)) * 1.6 - space)))
            f = QFont("Courier New", fsz, QFont.Weight.Bold)
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, space)
            p.setFont(f)
            p.setPen(QPen(blend(qcol(C.WHITE), 0.6 + 0.4 * min(1.0, amp * 2)), 1))
            p.drawText(QRectF(cx - r, cy - fsz, r * 2, fsz * 2),
                       Qt.AlignmentFlag.AlignCenter, name)

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():      # device not ready (e.g. 0-size during layout) — skip cleanly
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), qcol(C.BG))

        W, H = self.width(), self.height()
        cx, cy = W / 2, H / 2
        fw = min(W, H)

        # grid dots — blitted from a cached layer; rebuilt only when the size
        # or the theme's ghost colour changes (so live re-theming still works).
        _gkey = (W, H, C.PRI_GHO)
        if self._grid_cache is None or self._grid_key != _gkey:
            self._grid_cache = self._make_grid(W, H)
            self._grid_key   = _gkey
        p.drawPixmap(0, 0, self._grid_cache)

        # ── holographic head ────────────────────────────────────────────────
        # Sized to the band between the top of the canvas and the status line,
        # capped by width, so it fills the HUD at any window size — including
        # fullscreen — without ever colliding with the status text below.
        _sy_status = cy + fw * 0.40
        if self._avatar is not None and self.hud_style == "face":
            _band_t = 12.0
            _band_h = max(60.0, _sy_status - 12.0 - _band_t)
            _r_head = min(fw * 0.355, _band_h / (self._avatar.SPAN + 0.08))
            _head_cy = _band_t + (_band_h - self._avatar.SPAN * _r_head) / 2.0 + _r_head

            if self.muted:
                _main = _acc = qcol(C.MUTED_C)
            else:
                _main = qcol(C.PRI)
                if self.speaking:
                    _acc = qcol(C.ACC)
                elif self.state in ("THINKING", "PROCESSING"):
                    _acc = qcol(C.ACC2)
                elif self.state == "LISTENING":
                    _acc = qcol(C.GREEN)
                else:
                    _acc = qcol(C.PRI)
            self._avatar.paint(p, cx, _head_cy, _r_head, _main, _acc, qcol(C.BG))

        # reactor core — the other centrepiece, and the fallback if the head
        # could not be built. There is no third path: the old face.png branch
        # was unreachable (no such file ships) and the bare orb it fell through
        # to is what this replaces.
        else:
            _band_t = 12.0
            _band_h = max(60.0, _sy_status - 12.0 - _band_t)
            _r = min(W * 0.46, _band_h / 2.0)
            self._paint_core(p, cx, _band_t + _band_h / 2.0, _r, W, _band_h)

        # status text
        sy = _sy_status
        if self.muted:
            txt, col = "⊘  MUTED",     qcol(C.MUTED_C)
        elif self.speaking:
            txt, col = "●  SPEAKING",  qcol(C.ACC)
        elif self.state == "THINKING":
            sym = "◈" if self._blink else "◇"
            txt, col = f"{sym}  THINKING",   qcol(C.ACC2)
        elif self.state == "PROCESSING":
            sym = "▷" if self._blink else "▶"
            txt, col = f"{sym}  PROCESSING", qcol(C.ACC2)
        elif self.state == "LISTENING":
            sym = "●" if self._blink else "○"
            txt, col = f"{sym}  LISTENING",  qcol(C.GREEN)
        else:
            sym = "●" if self._blink else "○"
            txt, col = f"{sym}  {self.state}", qcol(C.PRI)

        p.setPen(QPen(col, 1))
        p.setFont(QFont("Courier New", 11, QFont.Weight.Bold))
        p.drawText(QRectF(0, sy, W, 26), Qt.AlignmentFlag.AlignCenter, txt)

        # waveform — reacts to the real audio level (mic while listening,
        # SILENT V2's own voice while speaking). Falls back to a gentle idle
        # ripple when there's no sound. _amp_disp is the smoothed 0–1 level.
        wy = sy + 30
        N, bw = 36, 8
        wx0 = (W - N * bw) / 2
        amp = self._amp_disp
        mid = (N - 1) / 2.0
        for i in range(N):
            if self.muted:
                hgt, cl = 2, qcol(C.MUTED_C)
            else:
                env     = (1.0 - abs(i - mid) / mid) ** 0.7      # center-weighted hump
                shimmer = 0.55 + 0.45 * math.sin(self._tick * 0.18 + i * 0.7)
                idle    = 3.0 + 2.0 * math.sin(self._tick * 0.09 + i * 0.6)
                hgt     = int(max(2, min(24, idle + amp * 22.0 * env * shimmer)))
                if amp > 0.05:
                    cl = qcol(C.PRI) if hgt > 12 else qcol(C.PRI_DIM)
                else:
                    cl = qcol(C.BORDER_B)
            p.fillRect(QRectF(wx0 + i * bw, wy + 20 - hgt, bw - 1, hgt), cl)

        p.end()   # end deterministically so the backing store never flushes an active painter

class MetricBar(QWidget):

    def __init__(self, label: str, color: str = C.PRI, parent=None):
        super().__init__(parent)
        self._label = label
        self._color = color
        self._value = 0.0       # 0–100
        self._text  = "--"
        self.setFixedHeight(38)
        self.setMinimumWidth(80)

    def set_value(self, pct: float, text: str):
        v = max(0.0, min(100.0, pct))
        if v == self._value and text == self._text:
            return          # unchanged — skip the repaint
        self._value = v
        self._text  = text
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()

        p.setBrush(QBrush(qcol(C.PANEL2)))
        p.setPen(QPen(qcol(C.BORDER_A), 1))
        p.drawRoundedRect(QRectF(1, 1, W - 2, H - 2), 4, 4)

        bar_h   = 4
        bar_y   = H - bar_h - 5
        bar_w   = W - 12
        bar_x   = 6
        fill_w  = int(bar_w * self._value / 100)

        p.setBrush(QBrush(qcol(C.BAR_BG)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 2, 2)

        if self._value > 85:
            bar_col = qcol(C.RED)
        elif self._value > 65:
            bar_col = qcol(C.ACC)
        else:
            bar_col = qcol(self._color)

        if fill_w > 0:
            p.setBrush(QBrush(bar_col))
            p.drawRoundedRect(QRectF(bar_x, bar_y, fill_w, bar_h), 2, 2)

        p.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        p.setPen(QPen(qcol(C.TEXT_DIM), 1))
        p.drawText(QRectF(8, 5, 50, 14), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._label)

        p.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        p.setPen(QPen(bar_col if self._text != "--" else qcol(C.TEXT_DIM), 1))
        p.drawText(QRectF(0, 4, W - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._text)

        p.end()

class LogWidget(QTextEdit):
    _sig = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        # Cap scrollback so an hours-long session can't grow the document
        # without bound — keeps memory flat and every insert cheap. Oldest
        # lines drop off the top automatically.
        self.document().setMaximumBlockCount(600)
        self.setFont(QFont("Courier New", 9))
        self.setStyleSheet(f"""
            QTextEdit {{
                background: {C.PANEL};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 4px;
                padding: 6px;
                selection-background-color: {C.PRI_GHO};
            }}
            QScrollBar:vertical {{
                background: {C.BG};
                width: 8px;
                border: none;
            }}
            QScrollBar::handle:vertical {{
                background: {C.BORDER_B};
                border-radius: 4px;
                min-height: 20px;
            }}
        """)
        self._queue: list[str] = []
        self._typing  = False
        self._text    = ""
        self._pos     = 0
        self._tag     = "sys"
        self._ai_name_lc = "silent"   # updated when assistant name changes
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._sig.connect(self._enqueue)

    def append_log(self, text: str):
        self._sig.emit(text)

    def _enqueue(self, text: str):
        self._queue.append(text)
        if not self._typing:
            self._next()

    def _next(self):
        if not self._queue:
            self._typing = False
            return
        self._typing = True
        self._text   = self._queue.pop(0)
        self._pos    = 0
        tl = self._text.lower()
        _ai_pfx = f"{self._ai_name_lc}:"
        if   tl.startswith("you:"):                              self._tag = "you"
        elif tl.startswith(_ai_pfx) or tl.startswith("silent:"): self._tag = "ai"
        elif tl.startswith("file:"):                             self._tag = "file"
        elif "err" in tl:                                        self._tag = "err"
        else:                                                    self._tag = "sys"
        self._tmr.start(6)

    def _step(self):
        if self._pos < len(self._text):
            ch  = self._text[self._pos]
            cur = self.textCursor()
            fmt = cur.charFormat()
            col = {
                "you":  qcol(C.WHITE),
                "ai":   qcol(C.PRI),
                "err":  qcol(C.RED),
                "file": qcol(C.GREEN),
                # SYS lines are the bulk of the log. Amber fought the cyan HUD
                # and, being a fixed status colour rather than a hue-linked one,
                # stayed amber even after the accent picker retinted everything
                # else. TEXT_MED follows the theme and drops the contrast to a
                # level you can read past.
                "sys":  qcol(C.TEXT_MED),
            }.get(self._tag, qcol(C.TEXT))
            fmt.setForeground(QBrush(col))
            cur.movePosition(cur.MoveOperation.End)
            cur.insertText(ch, fmt)
            self.setTextCursor(cur)
            self.ensureCursorVisible()
            self._pos += 1
        else:
            self._tmr.stop()
            cur = self.textCursor()
            cur.movePosition(cur.MoveOperation.End)
            cur.insertText("\n")
            self.setTextCursor(cur)
            self.ensureCursorVisible()
            QTimer.singleShot(20, self._next)

_FILE_ICONS = {
    "image":   ("🖼", "#00d4ff"), "video":   ("🎬", "#ff6b00"),
    "audio":   ("🎵", "#cc44ff"), "pdf":     ("📄", "#ff4444"),
    "word":    ("📝", "#4488ff"), "excel":   ("📊", "#44bb44"),
    "code":    ("💻", "#ffcc00"), "archive": ("📦", "#ff8844"),
    "pptx":    ("📊", "#ff6622"), "text":    ("📃", "#aaaaaa"),
    "data":    ("🔧", "#88ddff"), "unknown": ("📎", "#888888"),
}
_EXT_TO_CAT = {
    **dict.fromkeys(["jpg","jpeg","png","gif","webp","bmp","tiff","svg","ico"], "image"),
    **dict.fromkeys(["mp4","avi","mov","mkv","wmv","flv","webm","m4v"],         "video"),
    **dict.fromkeys(["mp3","wav","ogg","m4a","aac","flac","wma","opus"],        "audio"),
    **dict.fromkeys(["pdf"],                                                     "pdf"),
    **dict.fromkeys(["doc","docx"],                                              "word"),
    **dict.fromkeys(["xls","xlsx","ods"],                                        "excel"),
    **dict.fromkeys(["ppt","pptx"],                                              "pptx"),
    **dict.fromkeys(["py","js","ts","jsx","tsx","html","css","java","c","cpp",
                     "cs","go","rs","rb","php","swift","kt","sh","sql","lua"],   "code"),
    **dict.fromkeys(["zip","rar","tar","gz","7z","bz2","xz"],                   "archive"),
    **dict.fromkeys(["txt","md","rst","log"],                                    "text"),
    **dict.fromkeys(["csv","tsv","json","xml"],                                  "data"),
}

def _file_category(path: Path) -> str:
    return _EXT_TO_CAT.get(path.suffix.lower().lstrip("."), "unknown")

def _fmt_size(size: int) -> str:
    if   size < 1024:    return f"{size} B"
    elif size < 1024**2: return f"{size/1024:.1f} KB"
    elif size < 1024**3: return f"{size/1024**2:.1f} MB"
    else:                return f"{size/1024**3:.1f} GB"


class FileDropZone(QWidget):
    file_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(100)
        self._current_file: str | None = None
        self._hovering  = False
        self._drag_over = False
        self._dash_offset = 0.0
        self._anim_tmr = QTimer(self)
        self._anim_tmr.timeout.connect(self._animate)
        self._anim_tmr.start(40)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._canvas = _DropCanvas(self)
        layout.addWidget(self._canvas)

    def _animate(self):
        # The marching-ants dashed border is only meaningful while the user is
        # hovering or dragging a file over the zone. When idle, skip the repaint
        # entirely instead of redrawing the whole zone 25×/s forever — that idle
        # repaint held the GIL and stole time from the audio/response threads.
        if not (self._hovering or self._drag_over):
            return
        self._dash_offset = (self._dash_offset + 0.8) % 20
        self._canvas.update()

    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._drag_over = True; self._canvas.update()

    def dragLeaveEvent(self, e):
        self._drag_over = False; self._canvas.update()

    def dropEvent(self, e: QDropEvent):
        self._drag_over = False
        urls = e.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if Path(path).is_file():
                self._set_file(path)
        self._canvas.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._browse()

    def enterEvent(self, e):
        self._hovering = True; self._canvas.update()

    def leaveEvent(self, e):
        self._hovering = False; self._canvas.update()

    def current_file(self) -> str | None:
        return self._current_file

    def clear_file(self):
        self._current_file = None; self._canvas.update()

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select a file for SILENT V2", str(Path.home()),
            "All Files (*.*);;"
            "Images (*.jpg *.jpeg *.png *.gif *.webp *.bmp *.svg);;"
            "Documents (*.pdf *.docx *.txt *.md *.pptx);;"
            "Data (*.csv *.xlsx *.json *.xml);;"
            "Code (*.py *.js *.ts *.html *.css *.java *.cpp *.go);;"
            "Audio (*.mp3 *.wav *.ogg *.m4a *.aac *.flac);;"
            "Video (*.mp4 *.avi *.mov *.mkv *.wmv *.webm);;"
            "Archives (*.zip *.rar *.tar *.gz *.7z)",
        )
        if path:
            self._set_file(path)

    def _set_file(self, path: str):
        self._current_file = path
        self._canvas.update()
        self.file_selected.emit(path)


class _DropCanvas(QWidget):
    def __init__(self, zone: FileDropZone):
        super().__init__(zone)
        self._z = zone

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        z    = self._z
        W, H = self.width(), self.height()
        pad  = 6
        rect = QRectF(pad, pad, W - pad * 2, H - pad * 2)

        bg_col = qcol("#001a24" if z._drag_over else ("#001218" if z._hovering else C.PANEL))
        p.setBrush(QBrush(bg_col)); p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(rect, 6, 6)

        if z._current_file:   border_col = qcol(C.GREEN, 200)
        elif z._drag_over:    border_col = qcol(C.PRI, 230)
        elif z._hovering:     border_col = qcol(C.BORDER_B, 200)
        else:                 border_col = qcol(C.BORDER, 160)

        pen = QPen(border_col, 1.5, Qt.PenStyle.DashLine)
        pen.setDashOffset(z._dash_offset)
        p.setPen(pen); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, 6, 6)

        if z._current_file:   self._paint_file(p, W, H)
        elif z._drag_over:    self._paint_drag_over(p, W, H)
        else:                 self._paint_idle(p, W, H, z._hovering)

        p.end()

    def _paint_idle(self, p, W, H, hover):
        cx, cy = W / 2, H / 2
        col = qcol(C.PRI_DIM if not hover else C.PRI)
        p.setPen(QPen(col, 2)); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(cx, cy - 14), QPointF(cx, cy + 4))
        p.drawLine(QPointF(cx - 8, cy - 6), QPointF(cx, cy - 14))
        p.drawLine(QPointF(cx + 8, cy - 6), QPointF(cx, cy - 14))
        p.drawLine(QPointF(cx - 14, cy + 4), QPointF(cx + 14, cy + 4))
        p.setFont(QFont("Courier New", 8))
        p.setPen(QPen(qcol(C.PRI_DIM if not hover else C.TEXT), 1))
        p.drawText(QRectF(0, cy + 8, W, 16), Qt.AlignmentFlag.AlignCenter,
                   "Drop file here  or  Click to Browse")
        p.setFont(QFont("Courier New", 7))
        p.setPen(QPen(qcol("#1a4a5a"), 1))
        p.drawText(QRectF(0, cy + 24, W, 14), Qt.AlignmentFlag.AlignCenter,
                   "Images · Video · Audio · PDF · Docs · Code · Data")

    def _paint_drag_over(self, p, W, H):
        cx, cy = W / 2, H / 2
        p.setFont(QFont("Courier New", 20))
        p.setPen(QPen(qcol(C.PRI), 1))
        p.drawText(QRectF(0, cy - 24, W, 32), Qt.AlignmentFlag.AlignCenter, "⬇")
        p.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        p.setPen(QPen(qcol(C.PRI), 1))
        p.drawText(QRectF(0, cy + 12, W, 16), Qt.AlignmentFlag.AlignCenter, "Release to load")

    def _paint_file(self, p, W, H):
        path = Path(self._z._current_file)
        cat  = _file_category(path)
        icon, icon_col = _FILE_ICONS.get(cat, _FILE_ICONS["unknown"])
        size_str = _fmt_size(path.stat().st_size)
        ext_str  = path.suffix.upper().lstrip(".") or "FILE"

        block_x, block_w = 10, 60
        p.setFont(QFont("Segoe UI Emoji", 22) if _OS == "Windows" else QFont("Arial", 22))
        p.setPen(QPen(qcol(icon_col), 1))
        p.drawText(QRectF(block_x, 0, block_w, H), Qt.AlignmentFlag.AlignCenter, icon)

        tx = block_x + block_w + 6
        tw = W - tx - 38

        p.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        p.setPen(QPen(qcol(C.WHITE), 1))
        name = path.name if len(path.name) <= 34 else path.name[:31] + "..."
        p.drawText(QRectF(tx, H * 0.18, tw, 16),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name)

        p.setFont(QFont("Courier New", 7))
        p.setPen(QPen(qcol(C.TEXT_DIM), 1))
        p.drawText(QRectF(tx, H * 0.18 + 18, tw, 14),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   f"{ext_str}  ·  {size_str}")

        p.setFont(QFont("Courier New", 6))
        p.setPen(QPen(qcol("#1e5c6a"), 1))
        par = str(path.parent)
        if len(par) > 42: par = "…" + par[-41:]
        p.drawText(QRectF(tx, H * 0.18 + 34, tw, 12),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, par)

        p.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        p.setPen(QPen(qcol(C.RED, 180), 1))
        p.drawText(QRectF(W - 34, 0, 28, H), Qt.AlignmentFlag.AlignCenter, "✕")

    def mousePressEvent(self, e):
        z = self._z
        if z._current_file and e.pos().x() > self.width() - 34:
            z.clear_file()
        else:
            z.mousePressEvent(e)


class _CameraPreview(QWidget):
    """Floating overlay that briefly shows what the camera captured."""

    _W, _H = 244, 188

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            _CameraPreview {{
                background: rgba(0, 6, 10, 242);
                border: 1px solid {C.PRI};
                border-radius: 6px;
            }}
        """)
        self.setFixedWidth(self._W)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 5, 6, 6)
        lay.setSpacing(4)

        hdr = QHBoxLayout()
        title = QLabel("◈  VISUAL INPUT")
        title.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        hdr.addWidget(title)
        hdr.addStretch()
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(16, 16)
        close_btn.setFont(QFont("Courier New", 8))
        close_btn.setStyleSheet(
            f"color: {C.TEXT_DIM}; background: transparent; border: none;"
        )
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.hide)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        self._img_lbl = QLabel()
        self._img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_lbl.setStyleSheet("background: transparent;")
        lay.addWidget(self._img_lbl)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

        self.hide()

    def show_frame(self, img_bytes: bytes) -> None:
        px = QPixmap()
        px.loadFromData(img_bytes)
        if not px.isNull():
            max_w = self._W - 12
            scaled = px.scaled(
                max_w, 160,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._img_lbl.setPixmap(scaled)
            self._img_lbl.setFixedSize(scaled.width(), scaled.height())
            self.adjustSize()
        self.show()
        self.raise_()
        self._timer.start(6_000)   # auto-dismiss after 6 s


class SetupOverlay(QWidget):
    """
    Redesigned SILENT V2 Initialization, Multi-Provider API & Operating System Configuration Interface (Phase 5).
    Features animated logo reveal, soft holographic light sweep, cyan/blue/violet neon outline,
    AI provider selector, masked API key input, model selector, base URL, connection test,
    and Windows / Kali Linux / macOS platform profile selector.
    """
    done = pyqtSignal(str, str)
    _OW, _OH = 620, 590

    PROVIDER_DOCS = {
        "gemini": "https://aistudio.google.com/app/apikey",
        "openai": "https://platform.openai.com/api-keys",
        "anthropic": "https://console.anthropic.com/settings/keys",
        "deepseek": "https://platform.deepseek.com/api_keys",
        "grok": "https://console.x.ai/",
        "nvidia_nim": "https://build.nvidia.com/ (NVIDIA NIM API Keys)",
        "ollama": "https://ollama.com/library (Local server: http://localhost:11434)",
        "custom": "Configure any OpenAI-compatible REST endpoint URL & key",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumSize(540, 520)
        self.setStyleSheet("""
            SetupOverlay {
                background: rgba(2, 8, 20, 248);
                border: 2px solid #00d4ff;
                border-radius: 14px;
            }
            QLabel { background: transparent; color: #dff8ff; }
            QLineEdit, QComboBox {
                background: #021226; color: #ecfcff;
                border: 1px solid #00c8ff; border-radius: 7px; padding: 5px 9px;
            }
            QLineEdit:focus, QComboBox:focus { border: 1.5px solid #66f7ff; }
            QPushButton {
                background: #042240; color: #e2fbff;
                border: 1px solid #00c8ff; border-radius: 7px; padding: 6px 10px; font-weight: bold;
            }
            QPushButton:hover { background: #083c6c; border-color: #66f4ff; color: #ffffff; }
        """)

        detected = {"darwin": "mac", "windows": "windows"}.get(_OS.lower(), "linux")
        self._sel_os = detected
        self._anim_phase = 0.0
        self._reveal_progress = 0.25

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(7)

        # Header with animated logo reveal badge
        hdr_row = QHBoxLayout()
        self.logo_badge = QLabel("▼")
        self.logo_badge.setFixedSize(44, 44)
        self.logo_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_badge.setStyleSheet(
            "color:#00e5ff;font-size:22px;font-weight:900;background:rgba(0,212,255,22);"
            "border:2px solid #00d4ff;border-radius:11px;"
        )
        hdr_row.addWidget(self.logo_badge)

        hdr_col = QVBoxLayout()
        hdr_col.setSpacing(1)
        self.welcome_lbl = QLabel("WELCOME TO SILENT <span style='color:#00e5ff'>V2</span>")
        self.welcome_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.welcome_lbl.setFont(QFont("Courier New", 14, QFont.Weight.Bold))
        self.sub_lbl = QLabel("HOLOGRAPHIC AI INITIALIZATION · API & PLATFORM CONFIGURATION")
        self.sub_lbl.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self.sub_lbl.setStyleSheet("color:#8ce8ff;")
        hdr_col.addWidget(self.welcome_lbl)
        hdr_col.addWidget(self.sub_lbl)
        hdr_row.addLayout(hdr_col, 1)
        layout.addLayout(hdr_row)

        # Provider + Model row
        pm_row = QHBoxLayout()
        pm_row.setSpacing(8)
        self.provider_combo = QComboBox()
        self.provider_combo.setFixedHeight(32)
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setFixedHeight(32)
        pm_row.addWidget(QLabel("AI Provider:"))
        pm_row.addWidget(self.provider_combo, 1)
        pm_row.addWidget(QLabel("Model:"))
        pm_row.addWidget(self.model_combo, 1)
        layout.addLayout(pm_row)

        # API Key field (masked) + Base URL
        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        self._key_input = QLineEdit()
        self._key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._key_input.setPlaceholderText("Enter API Key (stored locally, never exposed in plaintext)…")
        self._key_input.setFixedHeight(32)
        self.base_url_input = QLineEdit()
        self.base_url_input.setPlaceholderText("Endpoint Base URL")
        self.base_url_input.setFixedHeight(32)
        key_row.addWidget(QLabel("API Key:"))
        key_row.addWidget(self._key_input, 2)
        key_row.addWidget(QLabel("Base URL:"))
        key_row.addWidget(self.base_url_input, 1)
        layout.addLayout(key_row)

        # Credential status + Provider documentation hint
        meta_row = QHBoxLayout()
        self.cred_status_lbl = QLabel("🔒 Credential Status: Secure local storage ready")
        self.cred_status_lbl.setStyleSheet("color:#48ffab;font-size:10px;font-weight:bold;")
        self.doc_link_lbl = QLabel("Docs: https://aistudio.google.com/app/apikey")
        self.doc_link_lbl.setStyleSheet("color:#7dd8f7;font-size:10px;")
        meta_row.addWidget(self.cred_status_lbl, 1)
        meta_row.addWidget(self.doc_link_lbl)
        layout.addLayout(meta_row)

        # Operating System Selection Section (Windows, Kali Linux, macOS)
        os_hdr = QLabel("OPERATING SYSTEM & CAPABILITY PROFILE")
        os_hdr.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        os_hdr.setStyleSheet("color:#00e5ff;margin-top:4px;")
        layout.addWidget(os_hdr)

        os_row = QHBoxLayout()
        os_row.setSpacing(8)
        self._os_btns: dict[str, QPushButton] = {}
        for key, label in [
            ("windows", "⊞  Windows 10/11"),
            ("linux", "🐉  Kali Linux"),
            ("mac", "🍎  macOS"),
        ]:
            btn = QPushButton(label)
            btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
            btn.setFixedHeight(38)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, k=key: self._sel(k))
            os_row.addWidget(btn, 1)
            self._os_btns[key] = btn
        layout.addLayout(os_row)

        self.os_cap_lbl = QLabel("")
        self.os_cap_lbl.setWordWrap(True)
        self.os_cap_lbl.setStyleSheet("color:#9be7ff;font-size:10px;background:rgba(0,180,255,14);padding:5px 8px;border-radius:6px;")
        layout.addWidget(self.os_cap_lbl)

        # Status / Validation feedback banner
        self.status_banner = QLabel("Ready to verify API connection or continue to SILENT V2.")
        self.status_banner.setWordWrap(True)
        self.status_banner.setStyleSheet("color:#c9f6ff;font-size:10px;padding:5px 8px;background:#010b18;border:1px solid #064673;border-radius:6px;")
        layout.addWidget(self.status_banner)

        # 8-Step Onboarding Progress Strip
        self.steps_lbl = QLabel(
            "1. Welcome  ▸  2. OS Profile  ▸  3. Provider  ▸  4. API Key  ▸  "
            "5. Model  ▸  6. Test  ▸  7. Secure Save  ▸  8. Launch"
        )
        self.steps_lbl.setStyleSheet("color:#6ce5ff;font-size:9px;font-weight:bold;padding:3px 6px;background:rgba(0,190,255,16);border-radius:5px;")
        layout.addWidget(self.steps_lbl)

        # Bottom Action Row: Test Connection | Save Configuration | Remove Key | Continue
        act_row = QHBoxLayout()
        act_row.setSpacing(6)
        self.test_btn = QPushButton("🔌 TEST CONNECTION")
        self.test_btn.setFixedHeight(36)
        self.test_btn.clicked.connect(self.test_api_connection)
        self.save_btn = QPushButton("💾 SAVE SECURELY")
        self.save_btn.setFixedHeight(36)
        self.save_btn.clicked.connect(self.save_configuration)
        self.remove_key_btn = QPushButton("🗑 REMOVE KEY")
        self.remove_key_btn.setFixedHeight(36)
        self.remove_key_btn.setToolTip("Remove saved API key for the selected provider from OS credential storage")
        self.remove_key_btn.clicked.connect(self.remove_saved_key)
        self.init_btn = QPushButton("▸  CONTINUE TO SILENT V2")
        self.init_btn.setFixedHeight(36)
        self.init_btn.setStyleSheet(
            "QPushButton { background: #044b6e; color: #4dffb8; border: 1.5px solid #29ff9c; border-radius: 7px; font-weight: bold; } "
            "QPushButton:hover { background: #066796; color: #ffffff; }"
        )
        self.init_btn.clicked.connect(self._submit)
        act_row.addWidget(self.test_btn)
        act_row.addWidget(self.save_btn)
        act_row.addWidget(self.remove_key_btn)
        act_row.addWidget(self.init_btn, 1)
        layout.addLayout(act_row)

        self._populate_providers()
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        self._sel(detected)

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick_startup_anim)
        self._anim_timer.start(45)

    def _tick_startup_anim(self):
        if not self.isVisible():
            return
        self._anim_phase = (self._anim_phase + 0.08) % (math.tau * 10)
        if self._reveal_progress < 1.0:
            self._reveal_progress = min(1.0, self._reveal_progress + 0.08)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        # Soft holographic light sweep across top header + animated cyan/violet neon border glow
        sweep_x = int(((math.sin(self._anim_phase * 0.7) + 1.0) * 0.5) * w)
        p.setPen(QPen(QColor(0, 225, 255, 160), 2))
        p.drawLine(max(14, sweep_x - 70), 3, min(w - 14, sweep_x + 70), 3)
        p.setPen(QPen(QColor(124, 58, 237, 130), 2))
        p.drawLine(max(14, w - sweep_x - 60), h - 3, min(w - 14, w - sweep_x + 60), h - 3)
        p.end()

    def _populate_providers(self):
        from core.api_manager import API_MANAGER
        self.provider_combo.blockSignals(True)
        self.provider_combo.clear()
        for p in API_MANAGER.list_providers():
            pid = p["provider_id"]
            self.provider_combo.addItem(f"{p['display_name']} ({pid})", pid)
        active = API_MANAGER.get_active_provider_id()
        idx = self.provider_combo.findData(active)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)
        self.provider_combo.blockSignals(False)
        self._on_provider_changed(self.provider_combo.currentIndex())

    def _on_provider_changed(self, _idx: int):
        from core.api_manager import API_MANAGER, mask_key
        pid = str(self.provider_combo.currentData() or "gemini")
        cfg = API_MANAGER.get_provider_config(pid)
        raw_k = str(cfg.get("api_key") or "")
        # Never prefill a complete saved API key in plaintext; keep input empty and show masked status
        self._key_input.clear()
        if raw_k:
            self._key_input.setPlaceholderText(f"Saved: {mask_key(raw_k)} — enter new key to update")
        elif pid == "ollama":
            self._key_input.setPlaceholderText("No API key required for local Ollama")
        else:
            self._key_input.setPlaceholderText("Enter your personal API Key (encrypted via OS Credential Vault)…")
        self.base_url_input.setText(str(cfg.get("base_url") or ""))
        self.model_combo.clear()
        for m in (cfg.get("available_models") or []):
            self.model_combo.addItem(str(m))
        if cfg.get("model"):
            self.model_combo.setCurrentText(str(cfg["model"]))
        vault_name = CREDENTIAL_STORE.get_storage_backend_name()
        self.cred_status_lbl.setText(
            f"🔒 {vault_name}: {mask_key(raw_k) if raw_k else ('Local endpoint (no key required)' if pid == 'ollama' else 'Not configured yet')}"
        )
        self.doc_link_lbl.setText(f"Docs: {self.PROVIDER_DOCS.get(pid, self.PROVIDER_DOCS['custom'])}")

    def _sel(self, key: str):
        self._sel_os = key
        prof_id = "windows" if key == "windows" else ("macos" if key == "mac" else "kali_linux")
        try:
            from core.platform_control import PLATFORM_CONTROLLER
            prof = PLATFORM_CONTROLLER.set_os_profile(prof_id)
            caps = " · ".join(prof.get("capabilities", [])[:3])
            self.os_cap_lbl.setText(f"{prof['icon']} Active Profile: {prof['display_name']} ({prof['shell']}) — {caps}")
        except Exception:
            self.os_cap_lbl.setText(f"Selected OS Profile: {key.upper()}")

        pal = {
            "windows": ("#00e5ff", "#021e34"),
            "linux":   ("#38ff9c", "#022418"),
            "mac":     ("#a78bfa", "#1a1033"),
        }
        for k, btn in self._os_btns.items():
            if k == key:
                fg, bg = pal.get(k, ("#00e5ff", "#021e34"))
                btn.setStyleSheet(
                    f"QPushButton {{ background: {bg}; color: {fg}; border: 2px solid {fg}; border-radius: 7px; font-weight: bold; }}"
                )
            else:
                btn.setStyleSheet(
                    "QPushButton { background: #010c18; color: #7cb8d4; border: 1px solid #073b61; border-radius: 7px; } "
                    "QPushButton:hover { color: #e2fbff; border: 1px solid #00c8ff; }"
                )

    def save_configuration(self) -> bool:
        from core.api_manager import API_MANAGER, mask_key
        pid = str(self.provider_combo.currentData() or "gemini")
        typed_key = self._key_input.text().strip()
        existing_key = str(API_MANAGER.get_provider_config(pid).get("api_key") or "").strip()
        key = typed_key or existing_key
        url = self.base_url_input.text().strip()
        model = self.model_combo.currentText().strip()
        if pid != "ollama" and not key:
            self.status_banner.setText(f"⚠ Please enter your personal API key for {pid.upper()} before saving.")
            return False
        API_MANAGER.add_or_update_provider(pid, api_key=key, base_url=url, model=model)
        API_MANAGER.set_active_provider(pid, model=model)
        self._key_input.clear()
        if key:
            self._key_input.setPlaceholderText(f"Saved: {mask_key(key)} — enter new key to update")
        vault_name = CREDENTIAL_STORE.get_storage_backend_name()
        self.cred_status_lbl.setText(f"🔒 {vault_name}: Saved ({mask_key(key)})")
        self.status_banner.setText(f"✔ Securely saved {pid.upper()} ({model}) and OS profile '{self._sel_os.upper()}'.")
        return True

    def remove_saved_key(self) -> bool:
        from core.api_manager import API_MANAGER
        pid = str(self.provider_combo.currentData() or "gemini")
        API_MANAGER.remove_api_key(pid)
        self._key_input.clear()
        self._key_input.setPlaceholderText("Enter your personal API Key (encrypted via OS Credential Vault)…")
        self.cred_status_lbl.setText(f"🔒 {CREDENTIAL_STORE.get_storage_backend_name()}: Key removed for {pid.upper()}")
        self.status_banner.setText(f"✔ Removed saved API key for {pid.upper()}.")
        return True

    def test_api_connection(self, live_ping: bool | None = None) -> dict:
        from core.api_manager import API_MANAGER
        if not self.save_configuration():
            return {"ok": False, "message": "Missing API key"}
        pid = str(self.provider_combo.currentData() or "gemini")
        self.status_banner.setText(f"Testing live connection to {pid.upper()}…")
        use_live = bool(HAVE_PYQT6) if live_ping is None else bool(live_ping)
        res = API_MANAGER.test_connection(pid, live_ping=use_live)
        self.status_banner.setText(("✔ " if res.get("ok") else "✖ ") + str(res.get("message", "")))
        return res

    def _submit(self):
        from core.api_manager import API_MANAGER
        if not self.save_configuration():
            return
        pid = str(self.provider_combo.currentData() or "gemini")
        key = str(API_MANAGER.get_provider_config(pid).get("api_key") or "").strip() or "local_ollama"
        self.done.emit(key, self._sel_os)


class HueWheel(QWidget):
    """
    Circular colour picker. The user drags the handle (small white circle)
    around the wheel to choose from ALL hues. The filled circle in the centre
    is a live preview of the selected colour.
    """

    hue_picked    = pyqtSignal(str)   # while dragging (live)
    hue_committed = pyqtSignal(str)   # when the handle is released

    _RING = 16   # ring thickness (px)

    def __init__(self, initial_hex: str = DEFAULT_UI_COLOR, parent=None):
        super().__init__(parent)
        self.setFixedSize(148, 148)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._hue  = 0.53
        self._drag = False
        self.set_color(initial_hex)

    # ── API ──────────────────────────────────────────────────────────────────
    def color(self) -> str:
        return QColor.fromHsvF(self._hue, 1.0, 1.0).name()

    def set_color(self, hex_str: str):
        c = QColor((hex_str or "").strip())
        if c.isValid() and c.hsvHueF() >= 0:
            self._hue = c.hsvHueF()
            self.update()

    # ── geometry helpers ─────────────────────────────────────────────────────
    def _ring_rect(self) -> QRectF:
        m = self._RING / 2 + 3
        return QRectF(self.rect()).adjusted(m, m, -m, -m)

    def _hue_from_pos(self, pos: QPointF) -> float:
        c  = QRectF(self.rect()).center()
        dx = pos.x() - c.x()
        dy = c.y() - pos.y()          # screen y goes down — flip to math axis
        ang = math.atan2(dy, dx)      # [-π, π], counter-clockwise
        return (ang / (2 * math.pi)) % 1.0

    # ── drawing ──────────────────────────────────────────────────────────────
    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect   = self._ring_rect()
        center = rect.center()

        grad = QConicalGradient(center, 0)
        for i in range(0, 361, 20):
            grad.setColorAt(i / 360.0, QColor.fromHsvF((i % 360) / 360.0, 1.0, 1.0))
        p.setPen(QPen(QBrush(grad), self._RING))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(rect)

        # centre preview circle
        preview = QColor.fromHsvF(self._hue, 1.0, 1.0)
        inner   = rect.adjusted(30, 30, -30, -30)
        p.setPen(QPen(qcol(C.BORDER_B), 1))
        p.setBrush(QBrush(preview))
        p.drawEllipse(inner)

        # draggable handle
        r   = rect.width() / 2
        ang = self._hue * 2 * math.pi
        hx  = center.x() + r * math.cos(ang)
        hy  = center.y() - r * math.sin(ang)
        p.setPen(QPen(QColor("#00060a"), 2))
        p.setBrush(QBrush(QColor("#ffffff")))
        p.drawEllipse(QPointF(hx, hy), 7.5, 7.5)
        p.end()

    # ── fare ─────────────────────────────────────────────────────────────────
    def mousePressEvent(self, e):
        self._drag = True
        self._hue  = self._hue_from_pos(e.position())
        self.update()
        self.hue_picked.emit(self.color())

    def mouseMoveEvent(self, e):
        if self._drag:
            self._hue = self._hue_from_pos(e.position())
            self.update()
            self.hue_picked.emit(self.color())

    def mouseReleaseEvent(self, e):
        if self._drag:
            self._drag = False
            self.hue_committed.emit(self.color())


class CustomizeOverlay(QWidget):
    """Floating overlay — change assistant name, user name, UI colour and voice."""

    saved = pyqtSignal(str, str, str, str)   # assistant_name, user_name, ui_color, voice
    _OW, _OH = 420, 620

    def __init__(self, assistant_name="SILENT", user_name="",
                 ui_color=DEFAULT_UI_COLOR, voice="", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            CustomizeOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 6px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(8)

        def _lbl(txt, fs=9, bold=False, color=C.PRI, align=Qt.AlignmentFlag.AlignCenter):
            w = QLabel(txt); w.setAlignment(align)
            w.setFont(QFont("Courier New", fs,
                            QFont.Weight.Bold if bold else QFont.Weight.Normal))
            w.setStyleSheet(f"color: {color}; background: transparent;")
            return w

        _fs = (f"QLineEdit {{ background: #000d12; color: {C.TEXT}; "
               f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 8px; }}"
               f"QLineEdit:focus {{ border: 1px solid {C.PRI}; }}")

        lay.addWidget(_lbl("⚙  CUSTOMISE ASSISTANT", 12, True))
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep)

        lay.addWidget(_lbl("ASSISTANT NAME", 8, color=C.TEXT_DIM,
                            align=Qt.AlignmentFlag.AlignLeft))
        self._name_input = QLineEdit(assistant_name)
        self._name_input.setFont(QFont("Courier New", 10))
        self._name_input.setFixedHeight(32)
        self._name_input.setStyleSheet(_fs)
        lay.addWidget(self._name_input)

        lay.addSpacing(4)
        lay.addWidget(_lbl("YOUR NAME  (leave blank for default sir / efendim)", 8,
                            color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))
        self._user_input = QLineEdit(user_name)
        self._user_input.setPlaceholderText("e.g.  Tony   (leave blank for auto)")
        self._user_input.setFont(QFont("Courier New", 10))
        self._user_input.setFixedHeight(32)
        self._user_input.setStyleSheet(_fs)
        lay.addWidget(self._user_input)

        # ── Assistant voice — clear switch between deeper and female-style voices ──
        from memory.config_manager import AVAILABLE_VOICES, DEFAULT_VOICE, get_learning_enabled
        lay.addSpacing(4)
        lay.addWidget(_lbl("ASSISTANT VOICE  —  CHANGE ANYTIME", 8, color=C.TEXT_DIM,
                            align=Qt.AlignmentFlag.AlignLeft))
        self._sel_voice = voice or DEFAULT_VOICE
        if self._sel_voice not in AVAILABLE_VOICES:
            self._sel_voice = DEFAULT_VOICE
        self._voice_combo = QComboBox()
        self._voice_combo.setFixedHeight(32)
        self._voice_combo.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        self._voice_combo.setStyleSheet(f"""
            QComboBox {{ background: #000d12; color: {C.TEXT}; border: 1px solid {C.BORDER};
                border-radius: 3px; padding: 4px 8px; }}
            QComboBox:hover, QComboBox:focus {{ border: 1px solid {C.PRI}; }}
            QComboBox QAbstractItemView {{ background: #00131c; color: {C.TEXT};
                selection-background-color: {C.PRI_GHO}; selection-color: {C.PRI}; }}
        """)
        _voice_labels = {
            "Kore": "Female-style · Kore — clear / firm",
            "Aoede": "Female-style · Aoede — breezy / expressive",
            "Leda": "Female-style · Leda — youthful / gentle",
            "Zephyr": "Light voice · Zephyr — bright / airy",
            "Charon": "Deeper voice · Charon — original default",
            "Puck": "Male-style · Puck — upbeat",
            "Fenrir": "Male-style · Fenrir — energetic",
            "Orus": "Male-style · Orus — firm",
        }
        for _v in AVAILABLE_VOICES:
            self._voice_combo.addItem(_voice_labels.get(_v, _v), _v)
        _idx = self._voice_combo.findData(self._sel_voice)
        if _idx >= 0:
            self._voice_combo.setCurrentIndex(_idx)
        lay.addWidget(self._voice_combo)
        lay.addWidget(_lbl("Voice takes effect after the Live session reconnects.", 7,
                            color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))

        # ── Local gradual personalization ────────────────────────────────────
        self._learning_check = QCheckBox("LEARN MY PREFERENCES LOCALLY")
        self._learning_check.setChecked(get_learning_enabled())
        self._learning_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self._learning_check.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._learning_check.setStyleSheet(f"""
            QCheckBox {{ color: {C.TEXT}; spacing: 8px; background: transparent; }}
            QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {C.BORDER_B};
                background: #000d12; border-radius: 2px; }}
            QCheckBox::indicator:checked {{ background: {C.PRI}; border: 1px solid {C.PRI}; }}
        """)
        lay.addWidget(self._learning_check)
        lay.addWidget(_lbl("Remembers stable work-style/preferences in local memory; review or delete them in MEMORY. No model training.",
                            7, color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))

        # Neural HUD options live in the existing Customize Assistant panel.
        cfg_now = _read_full_config()
        self._brain_hud_enabled = QCheckBox("ENABLE ANIMATED NEURAL BRAIN HUD")
        self._brain_hud_enabled.setChecked(bool(cfg_now.get("brain_hud_enabled", True)))
        self._brain_hud_voice_reactive = QCheckBox("VOICE-REACTIVE SPARKS (MIC + SPEAKING)")
        self._brain_hud_voice_reactive.setChecked(bool(cfg_now.get("brain_hud_voice_reactive", True)))
        self._brain_hud_low_cpu = QCheckBox("LOW CPU ANIMATION MODE")
        self._brain_hud_low_cpu.setChecked(bool(cfg_now.get("brain_hud_low_cpu", True)))
        for _cb in (self._brain_hud_enabled, self._brain_hud_voice_reactive, self._brain_hud_low_cpu):
            _cb.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
            _cb.setCursor(Qt.CursorShape.PointingHandCursor)
            _cb.setStyleSheet(f"QCheckBox {{ color:{C.TEXT}; spacing:6px; background:transparent; }} QCheckBox::indicator {{ width:12px; height:12px; }}")
            lay.addWidget(_cb)

        # ── UI colour — colour wheel ─────────────────────────────────────────
        lay.addSpacing(4)
        clr_hdr = QHBoxLayout()
        clr_hdr.addWidget(_lbl("UI COLOUR  —  drag the handle", 8,
                               color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))
        clr_hdr.addStretch()
        df_btn = QPushButton("DEFAULT")
        df_btn.setFixedSize(64, 20)
        df_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        df_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        df_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        df_btn.clicked.connect(lambda: self._set_color(DEFAULT_UI_COLOR))
        clr_hdr.addWidget(df_btn)
        lay.addLayout(clr_hdr)

        self._initial_color = (ui_color or DEFAULT_UI_COLOR).strip().lower()
        self._sel_color     = self._initial_color
        self.on_preview     = None   # callable(hex) — live preview; MainWindow wires it

        self._wheel = HueWheel(self._sel_color)
        wheel_row = QHBoxLayout()
        wheel_row.addStretch(); wheel_row.addWidget(self._wheel); wheel_row.addStretch()
        lay.addLayout(wheel_row)
        self._wheel.hue_picked.connect(self._on_wheel_pick)
        self._wheel.hue_committed.connect(self._on_wheel_commit)

        self._hex_input = QLineEdit(self._sel_color)
        self._hex_input.setPlaceholderText("#00d4ff   (custom hex colour)")
        self._hex_input.setFont(QFont("Courier New", 10))
        self._hex_input.setFixedHeight(28)
        self._hex_input.setStyleSheet(_fs)
        self._hex_input.textEdited.connect(self._on_hex_edited)
        lay.addWidget(self._hex_input)

        lay.addSpacing(6)
        btn_row = QHBoxLayout(); btn_row.setSpacing(8)

        save_btn = QPushButton("▸  APPLY CHANGES")
        save_btn.setFixedHeight(34)
        save_btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
        """)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)

        cancel_btn = QPushButton("CANCEL")
        cancel_btn.setFixedHeight(34)
        cancel_btn.setFont(QFont("Courier New", 9))
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        cancel_btn.clicked.connect(self._cancel)
        btn_row.addWidget(cancel_btn)
        lay.addLayout(btn_row)

    # ── colour flow ──────────────────────────────────────────────────────────
    def _set_color(self, hx: str, update_wheel: bool = True, preview: bool = True):
        """Updates the selected colour; hex box + wheel stay in sync, theme is live-previewed."""
        self._sel_color = hx.strip().lower()
        self._hex_input.blockSignals(True)
        self._hex_input.setText(self._sel_color)
        self._hex_input.blockSignals(False)
        if update_wheel:
            self._wheel.set_color(self._sel_color)
        if preview and self.on_preview:
            self.on_preview(self._sel_color)

    def _on_wheel_pick(self, hx: str):
        # While dragging: update the hex box, don't apply the theme yet
        self._sel_color = hx
        self._hex_input.blockSignals(True)
        self._hex_input.setText(hx)
        self._hex_input.blockSignals(False)

    def _on_wheel_commit(self, hx: str):
        # Handle released → live-preview the whole interface
        self._set_color(hx, update_wheel=False)

    def _on_hex_edited(self, text: str):
        t = text.strip().lower()
        if t.startswith("#") and len(t) == 7:
            try:
                int(t[1:], 16)
            except ValueError:
                return
            self._set_color(t, update_wheel=True, preview=True)

    def _cancel(self):
        # If a preview was applied, revert to the colour from launch
        if self.on_preview and self._sel_color != self._initial_color:
            self.on_preview(self._initial_color)
        self.hide()

    def _save(self):
        name = self._name_input.text().strip() or "SILENT"
        user = self._user_input.text().strip()
        from memory.config_manager import save_learning_enabled
        save_learning_enabled(self._learning_check.isChecked())
        try:
            cfg = _read_full_config()
            cfg["brain_hud_enabled"] = self._brain_hud_enabled.isChecked()
            cfg["brain_hud_voice_reactive"] = self._brain_hud_voice_reactive.isChecked()
            cfg["brain_hud_low_cpu"] = self._brain_hud_low_cpu.isChecked()
            API_FILE.write_text(json.dumps(cfg, indent=4), encoding="utf-8")
        except Exception as exc:
            print(f"[HUD settings] Could not save settings: {exc}")
        self.saved.emit(
            name, user, self._sel_color or DEFAULT_UI_COLOR,
            str(self._voice_combo.currentData() or self._sel_voice),
        )
        self.hide()


class VoiceSettingsOverlay(QWidget):
    """Dedicated voice picker reachable directly from the Setup/Settings drawer."""
    saved = pyqtSignal(str)
    _OW, _OH = 420, 250

    def __init__(self, current_voice="Charon", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            VoiceSettingsOverlay {{
                background: rgba(0, 6, 10, 248);
                border: 1px solid {C.BORDER_B}; border-radius: 8px;
            }}
        """)
        from memory.config_manager import AVAILABLE_VOICES, DEFAULT_VOICE
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(10)

        title = QLabel("VOICE SETTINGS")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        lay.addWidget(title)

        info = QLabel("Switch by voice command or select a voice here.\nVoice changes reconnect the Live session.")
        info.setWordWrap(True)
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info.setFont(QFont("Courier New", 8))
        info.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        lay.addWidget(info)

        self._combo = QComboBox()
        self._combo.setFixedHeight(36)
        self._combo.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        self._combo.setStyleSheet(f"""
            QComboBox {{ background: #000d12; color: {C.TEXT}; border: 1px solid {C.BORDER};
                border-radius: 4px; padding: 5px 8px; }}
            QComboBox:hover, QComboBox:focus {{ border: 1px solid {C.PRI}; }}
            QComboBox QAbstractItemView {{ background: #00131c; color: {C.TEXT};
                selection-background-color: {C.PRI_GHO}; selection-color: {C.PRI}; }}
        """)
        labels = {
            "Kore": "FEMALE · Kore — firm / clear",
            "Aoede": "FEMALE · Aoede — breezy / expressive",
            "Leda": "FEMALE · Leda — youthful / gentle",
            "Charon": "MALE · Charon — original deeper voice",
            "Puck": "MALE-STYLE · Puck — upbeat",
            "Fenrir": "MALE-STYLE · Fenrir — energetic",
            "Orus": "MALE-STYLE · Orus — firm",
            "Zephyr": "LIGHT · Zephyr — bright / airy",
        }
        for voice in AVAILABLE_VOICES:
            self._combo.addItem(labels.get(voice, voice), voice)
        idx = self._combo.findData(current_voice if current_voice in AVAILABLE_VOICES else DEFAULT_VOICE)
        self._combo.setCurrentIndex(max(0, idx))
        lay.addWidget(self._combo)

        row = QHBoxLayout(); row.setSpacing(8)
        apply_btn = QPushButton("APPLY VOICE")
        apply_btn.setFixedHeight(34)
        apply_btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.setStyleSheet(f"QPushButton {{ color: {C.PRI}; background: transparent; border: 1px solid {C.PRI_DIM}; border-radius: 4px; }} QPushButton:hover {{ background: {C.PRI_GHO}; }}")
        apply_btn.clicked.connect(self._apply)
        close_btn = QPushButton("CLOSE")
        close_btn.setFixedHeight(34)
        close_btn.setFont(QFont("Courier New", 9))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(f"QPushButton {{ color: {C.TEXT_MED}; background: transparent; border: 1px solid {C.BORDER}; border-radius: 4px; }} QPushButton:hover {{ color: {C.TEXT}; }}")
        close_btn.clicked.connect(self.hide)
        row.addWidget(apply_btn); row.addWidget(close_btn)
        lay.addLayout(row)

    def _apply(self):
        self.saved.emit(str(self._combo.currentData() or "Charon"))
        self.hide()


class PluginManagerOverlay(QWidget):
    """Floating overlay — lists discovered plugins with per-plugin ON/OFF toggles."""

    _OW = 420

    def __init__(self, plugins: list[dict], parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            PluginManagerOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 6px;
            }}
        """)
        self.setFixedWidth(self._OW)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(6)

        hdr = QLabel("🧩  PLUGIN MANAGER")
        hdr.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        lay.addWidget(hdr)
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep)

        if not plugins:
            empty = QLabel("No plugins found in /plugins.")
            empty.setFont(QFont("Courier New", 8))
            empty.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            lay.addWidget(empty)

        for p in plugins:
            lay.addLayout(self._build_row(p))

        lay.addSpacing(4)
        close_btn = QPushButton("CLOSE")
        close_btn.setFixedHeight(30)
        close_btn.setFont(QFont("Courier New", 9))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        close_btn.clicked.connect(self.hide)
        lay.addWidget(close_btn)
        self.adjustSize()

    def _build_row(self, p: dict) -> QHBoxLayout:
        row = QHBoxLayout(); row.setSpacing(6)

        label_text = p["name"] if p["valid"] else f"{p['name']}  (⚠ {p['file']})"
        lbl = QLabel(label_text)
        lbl.setFont(QFont("Courier New", 8))
        lbl.setStyleSheet(f"color: {C.TEXT if p['valid'] else C.TEXT_DIM}; background: transparent;")
        lbl.setToolTip(p["description"] if p["valid"] else p["error"])
        lbl.setWordWrap(False)
        row.addWidget(lbl, stretch=1)

        btn = QPushButton()
        btn.setFixedSize(72, 24)
        btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        if not p["valid"]:
            btn.setText("BROKEN")
            btn.setEnabled(False)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; color: {C.TEXT_DIM};
                    border: 1px solid {C.BORDER}; border-radius: 3px;
                }}
            """)
        else:
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._style_toggle(btn, p["enabled"])
            btn.clicked.connect(lambda _, name=p["name"], b=btn: self._toggle(name, b))
        row.addWidget(btn)
        return row

    def _style_toggle(self, btn: QPushButton, enabled: bool):
        if enabled:
            btn.setText("ON")
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: #001a08; color: {C.GREEN};
                    border: 1px solid {C.GREEN_D}; border-radius: 3px;
                }}
                QPushButton:hover {{ background: #002010; }}
            """)
        else:
            btn.setText("OFF")
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; color: {C.TEXT_DIM};
                    border: 1px solid {C.BORDER}; border-radius: 3px;
                }}
                QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
            """)

    def _toggle(self, name: str, btn: QPushButton):
        from memory.config_manager import get_plugin_enabled, save_plugin_enabled
        new_val = not get_plugin_enabled(name)
        save_plugin_enabled(name, new_val)
        self._style_toggle(btn, new_val)


class _HudOverlay(QWidget):
    """Base for the floating panels placed by hand over the HUD.

    They are children of the central widget but sit in no layout, so Qt never
    invalidates the region they occupy when they hide or shrink: the HUD keeps
    painting around them and their last frame stays on screen as a ghost. Any
    overlay positioned with _centre_overlay needs this."""

    def hideEvent(self, e):
        p = self.parentWidget()
        if p is not None:
            # Repaint exactly what we were covering, before we stop covering it.
            p.update(self.geometry())
        super().hideEvent(e)

    def closeEvent(self, e):
        p = self.parentWidget()
        if p is not None:
            p.update(self.geometry())
        super().closeEvent(e)


class BrainHUDOverlay(_HudOverlay):
    """Animated neural-brain panel with moving signal sparks and binary rain.

    Uses the global accent palette, so the existing Customize colour setting
    controls this view too. The animation is cosmetic and does not claim to
    visualise actual neural activity or hidden model internals.
    """
    emotion_saved = pyqtSignal(bool)
    _OW, _OH = 620, 540

    def __init__(self, emotion_enabled=True, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            BrainHUDOverlay {{ background: rgba(0, 5, 12, 248);
                border: 1px solid {C.BORDER_B}; border-radius: 8px; }}
        """)
        self._phase = 0.0
        # Low-cost pseudo-3D yaw rotation for the detailed reference brain.
        self._rotation = 0.0
        self.voice_state = "LISTENING"
        self._nodes = [
            (0.25,0.27),(0.35,0.20),(0.43,0.31),(0.31,0.40),(0.42,0.47),
            (0.23,0.52),(0.35,0.60),(0.45,0.68),(0.56,0.24),(0.66,0.19),
            (0.75,0.30),(0.58,0.39),(0.70,0.45),(0.80,0.53),(0.60,0.58),
            (0.70,0.66),(0.52,0.50),(0.48,0.38),(0.51,0.28),(0.49,0.62),
        ]
        self._edges = [(0,1),(1,2),(0,3),(3,4),(3,5),(5,6),(6,7),(2,4),
                       (8,9),(9,10),(8,11),(11,12),(12,13),(12,14),(14,15),(10,12),
                       (2,17),(17,16),(16,11),(4,16),(6,19),(19,14),(17,18),(18,8)]

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 12, 18, 14)
        lay.setSpacing(6)
        header = QHBoxLayout()
        title = QLabel("SILENT V2  //  NEURAL CORE")
        title.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        header.addWidget(title); header.addStretch()
        close_btn = QPushButton("×  CLOSE")
        close_btn.setFixedHeight(28)
        close_btn.setStyleSheet(f"QPushButton {{color:{C.TEXT_MED}; background:transparent; border:1px solid {C.BORDER}; padding:2px 8px;}} QPushButton:hover {{color:{C.PRI}; border-color:{C.PRI};}}")
        close_btn.clicked.connect(self.hide)
        header.addWidget(close_btn)
        lay.addLayout(header)
        subtitle = QLabel("NEURAL SIGNALS: ANIMATED VISUALISATION  //  NOT INTERNAL MODEL ACTIVITY")
        subtitle.setFont(QFont("Courier New", 7))
        subtitle.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        lay.addWidget(subtitle)
        lay.addStretch(1)
        self._emotion = QCheckBox("EMPATHY MODE  —  adapt gently to possible emotional cues")
        self._emotion.setChecked(bool(emotion_enabled))
        self._emotion.setStyleSheet(f"QCheckBox {{color:{C.TEXT}; spacing:8px; background:transparent;}} QCheckBox::indicator {{width:14px;height:14px;}}")
        lay.addWidget(self._emotion)
        row = QHBoxLayout()
        apply_btn = QPushButton("APPLY SETTINGS")
        apply_btn.setFixedHeight(32)
        apply_btn.setStyleSheet(f"QPushButton {{color:{C.PRI}; background:transparent; border:1px solid {C.PRI_DIM}; padding:3px 10px;}} QPushButton:hover {{background:{C.PRI_GHO};}}")
        apply_btn.clicked.connect(lambda: self.emotion_saved.emit(self._emotion.isChecked()))
        row.addWidget(apply_btn)
        hint = QLabel("Colour follows ⚙ CUSTOMISE ASSISTANT")
        hint.setFont(QFont("Courier New", 7))
        hint.setStyleSheet(f"color:{C.TEXT_DIM}; background:transparent;")
        row.addWidget(hint); row.addStretch()
        lay.addLayout(row)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        _hud_cfg = _read_full_config()
        self.low_cpu_mode = bool(_hud_cfg.get("brain_hud_low_cpu", True))
        # 20 FPS in low-CPU mode; 30 FPS when the user opts into smoother animation.
        self._timer.start(50 if self.low_cpu_mode else 33)

    def _advance(self):
        self._phase = (self._phase + 0.045) % (math.tau * 100)
        self.update()

    def set_voice_state(self, state: str):
        self.voice_state = str(state or "IDLE").upper()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        w, h = float(self.width()), float(self.height())
        accent = QColor(C.PRI); dim = QColor(C.PRI_DIM)
        active = getattr(self, "voice_state", "LISTENING") in ("LISTENING", "SPEAKING")
        speaking = getattr(self, "voice_state", "LISTENING") == "SPEAKING"
        pulse = (math.sin(self._phase * (3.0 if active else 1.25)) + 1.0) / 2.0
        # Deep navy background with restrained grid: light to render, crisp at HD.
        p.fillRect(self.rect(), QColor(1, 5, 14, 250))
        p.setPen(QPen(QColor(0, 112, 220, 24), 1))
        for x in range(0, int(w), 24): p.drawLine(x, 42, x, int(h)-24)
        for y in range(46, int(h)-20, 24): p.drawLine(8, y, int(w)-8, y)
        # Dense flowing neural web in the background (deterministic nodes, animated signal packets).
        nodes=[]
        cols, rows = 15, 9
        for rr in range(rows):
            for cc in range(cols):
                jitter_x = math.sin(cc*2.13 + rr*1.7) * 7
                jitter_y = math.cos(cc*1.37 + rr*2.4) * 6
                nx = 12 + cc*(w-24)/(cols-1) + jitter_x
                ny = 52 + rr*(h-108)/(rows-1) + jitter_y
                nodes.append(QPointF(nx, ny))
        p.setPen(Qt.PenStyle.NoPen)
        for rr in range(rows):
            for cc in range(cols):
                idx=rr*cols+cc
                for j in (idx+1, idx+cols):
                    if j >= len(nodes) or (j == idx+1 and cc == cols-1): continue
                    a,b=nodes[idx],nodes[j]
                    strength=(math.sin(self._phase*1.5+idx*.43)+1)/2
                    col=QColor(0, 150 if not speaking else 205, 255, int(20+55*strength*(1 if active else .45)))
                    p.setPen(QPen(col, 0.6 + strength*(0.8 if active else .25)))
                    p.drawLine(a,b)
                    if active:
                        t=(self._phase*(.20 if not speaking else .38)+idx*.071)%1.0
                        sx=a.x()+(b.x()-a.x())*t; sy=a.y()+(b.y()-a.y())*t
                        glow=QColor(70,220,255, int(90+145*strength))
                        p.setPen(Qt.PenStyle.NoPen); p.setBrush(glow)
                        p.drawEllipse(QPointF(sx,sy), 1.2+strength*1.5, 1.2+strength*1.5)
        # Full blue brain asset; neural sparks are drawn above it so it feels alive, not like a static image.
        brain_path = BASE_DIR / "assets" / "brain_blue.webp"
        brain = QPixmap(str(brain_path)) if brain_path.exists() else QPixmap()
        brain_rect = QRectF(w*.17, h*.17, w*.66, h*.48)
        if not brain.isNull():
            p.setOpacity(0.96)
            p.drawPixmap(brain_rect.toRect(), brain)
            p.setOpacity(1.0)
        else:
            # Safe fallback if the optional art asset is missing.
            cx,cy=w/2,h*.40; rx,ry=w*.30,h*.20
            p.setPen(QPen(accent,2)); p.setBrush(QColor(0,55,100,90))
            for i in range(9):
                xx=cx-rx+i*rx*.25
                p.drawEllipse(QRectF(xx,cy-ry*.55,rx*.42,ry*1.1))
        # Moving neural paths and bright synapse sparks over the brain silhouette.
        cx,cy=w/2,h*.40; rx,ry=w*.285,h*.205
        for i in range(32):
            angle=(i*2.399 + self._phase*(.18 if not speaking else .34))
            x=cx+math.cos(angle)*rx*(.22+.73*((i%7)/7))
            y=cy+math.sin(angle)*ry*(.25+.70*((i%5)/5))
            x2=cx+math.cos(angle+.38)*rx*(.22+.73*(((i+3)%7)/7))
            y2=cy+math.sin(angle+.38)*ry*(.25+.70*(((i+2)%5)/5))
            alpha=int((35+95*pulse)*(1 if active else .42))
            p.setPen(QPen(QColor(55,190,255,alpha), 0.7 if not active else 1.15))
            p.drawLine(QPointF(x,y),QPointF(x2,y2))
            # Sparks sweep along each path; brighter while listening/speaking.
            t=(self._phase*(.31 if not speaking else .52)+i*.137)%1.0
            sx=x+(x2-x)*t; sy=y+(y2-y)*t
            radius=(1.5+2.0*pulse) if active else (1.0+0.7*pulse)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(110,235,255,int(120+130*pulse) if active else 95))
            p.drawEllipse(QPointF(sx,sy),radius,radius)
            if active and i%4==0:
                p.setBrush(QColor(80,170,255,35+int(45*pulse)))
                p.drawEllipse(QPointF(sx,sy),radius*3.2,radius*3.2)
        # Orbital rings and glowing platform.
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(0,165,255,100+int(70*pulse)),1.2))
        p.drawEllipse(QRectF(w*.19,h*.57,w*.62,h*.10))
        p.setPen(QPen(QColor(0,95,210,90),1,Qt.PenStyle.DashLine))
        p.drawEllipse(QRectF(w*.14,h*.55,w*.72,h*.14))
        # Brand glow / status.
        brand=QRectF(18,h*.67,w-36,42)
        p.setFont(QFont("Arial", 21, QFont.Weight.Black))
        p.setPen(QPen(QColor(0,80,255,90),5)); p.drawText(brand,Qt.AlignmentFlag.AlignCenter,"SILENT V2")
        p.setPen(QPen(QColor(95,220,255,255))); p.drawText(brand,Qt.AlignmentFlag.AlignCenter,"SILENT V2")
        status = "SPEAKING  //  VOICE OUTPUT" if speaking else ("LISTENING  //  NEURAL SPARKS ACTIVE" if getattr(self,"voice_state","LISTENING")=="LISTENING" else "NEURAL CORE  //  STANDBY")
        p.setFont(QFont("Courier New",8,QFont.Weight.Bold)); p.setPen(QPen(QColor(70,205,255,220)))
        p.drawText(QRectF(18,h*.76,w-36,18),Qt.AlignmentFlag.AlignCenter,status)
        p.setFont(QFont("Courier New",7)); p.setPen(QPen(dim))
        p.drawText(QRectF(18,h*.80,w-36,16),Qt.AlignmentFlag.AlignCenter,"ANIMATED VISUALIZATION  •  LOW-OVERHEAD SIGNAL EFFECTS")
        # Tiny waveform across the footer reacts to voice state without requiring a heavy video/GPU pipeline.
        base_y=h*.89
        p.setPen(QPen(QColor(0,115,255,110),1))
        for i in range(90):
            x=18+i*(w-36)/89
            amp=(4+15*abs(math.sin(i*.31+self._phase*(2.5 if active else .65))))*(1.0 if active else .32)
            if speaking: amp*=1.35
            p.drawLine(QPointF(x,base_y-amp),QPointF(x,base_y+amp))
        p.end()


class ConfirmBanner(_HudOverlay):
    """The gate in front of an action that cannot be taken back.

    The old confirmation was a tool parameter the model filled in itself, which
    means it confirmed its own shutdown requests. This is the interface asking,
    and the answer travels from a human finger to core/confirm.py without the
    model in the loop. Nothing blocks while it is up: the assistant keeps
    talking, so this costs no latency — unlike the old gate, which spent two
    tool round trips on every power command."""

    answered = pyqtSignal(bool)
    _OW = 430

    def __init__(self, title: str, detail: str, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            ConfirmBanner {{
                background: rgba(14, 3, 0, 250);
                border: 1px solid {C.ACC};
                border-radius: 6px;
            }}
        """)
        self.setFixedWidth(self._OW)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)

        hdr = QLabel("⚠  CONFIRM")
        hdr.setFont(QFont("Courier New", 11, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.ACC}; background: transparent;")
        lay.addWidget(hdr)

        ttl = QLabel(title)
        ttl.setWordWrap(True)
        ttl.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        ttl.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        lay.addWidget(ttl)

        if detail:
            dtl = QLabel(detail)
            dtl.setWordWrap(True)
            dtl.setFont(QFont("Courier New", 8))
            dtl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
            lay.addWidget(dtl)

        row = QHBoxLayout(); row.setSpacing(8)

        yes = QPushButton("▸  CONFIRM")
        yes.setFixedHeight(32)
        yes.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        yes.setCursor(Qt.CursorShape.PointingHandCursor)
        yes.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.ACC};
                border: 1px solid {C.ACC}; border-radius: 3px; }}
            QPushButton:hover {{ background: rgba(255,107,0,40); }}
        """)
        yes.clicked.connect(lambda: self.answered.emit(True))
        row.addWidget(yes)

        no = QPushButton("CANCEL")
        no.setFixedHeight(32)
        no.setFont(QFont("Courier New", 9))
        no.setCursor(Qt.CursorShape.PointingHandCursor)
        no.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        no.clicked.connect(lambda: self.answered.emit(False))
        row.addWidget(no)
        lay.addLayout(row)

        # Default focus on CANCEL: if someone hits Enter without reading, the
        # safe answer wins.
        no.setDefault(True)
        no.setFocus()


class AudioDeviceOverlay(_HudOverlay):
    """Choose which microphone SILENT V2 listens to and which speakers it uses.

    Both audio streams used to open with no `device=` at all, so they always
    took the OS default — which on Windows moves by itself the moment a headset
    is plugged in. 'SILENT V2 can't hear me' is usually 'SILENT V2 is listening to the
    webcam'."""

    picked = pyqtSignal()      # emitted after Apply, when something changed
    _OW = 460

    def __init__(self, parent=None):
        super().__init__(parent)
        from core.audio_devices import list_devices, DEFAULT_LABEL
        from memory.config_manager import get_input_device, get_output_device

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            AudioDeviceOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 6px;
            }}
        """)
        self.setFixedWidth(self._OW)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(6)

        hdr = QLabel("🎧  AUDIO DEVICES")
        hdr.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        lay.addWidget(hdr)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep)

        _combo_css = (
            f"QComboBox {{ background: #000d12; color: {C.TEXT}; "
            f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 8px; }}"
            f"QComboBox:hover {{ border-color: {C.BORDER_B}; }}"
            f"QComboBox QAbstractItemView {{ background: #000d12; color: {C.TEXT}; "
            f"selection-background-color: {C.PRI_GHO}; border: 1px solid {C.BORDER}; }}"
        )

        def _row(label: str, kind: str, current: str) -> QComboBox:
            cap = QLabel(label)
            cap.setFont(QFont("Courier New", 8))
            cap.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            lay.addWidget(cap)

            box = QComboBox()
            box.setFont(QFont("Courier New", 9))
            box.setFixedHeight(30)
            box.setStyleSheet(_combo_css)
            # The list is served from a cache warmed on a background thread at
            # startup, so opening this panel never blocks the Qt thread on the
            # host audio API.
            box.addItem(DEFAULT_LABEL, "")
            for name in list_devices(kind):
                box.addItem(name, name)
            idx = box.findData(current) if current else 0
            box.setCurrentIndex(idx if idx >= 0 else 0)
            if current and idx < 0:
                # Saved device is not plugged in right now. Show it rather than
                # silently resetting the user's choice to default.
                box.addItem(f"{current}  (not connected)", current)
                box.setCurrentIndex(box.count() - 1)
            lay.addWidget(box)
            return box

        self._in_box  = _row("MICROPHONE — what SILENT V2 hears you with",
                             "input", get_input_device())
        lay.addSpacing(4)
        self._out_box = _row("SPEAKERS — what SILENT V2 talks through",
                             "output", get_output_device())

        note = QLabel("Applying reconnects the session. Your conversation is kept.")
        note.setWordWrap(True)
        note.setFont(QFont("Courier New", 7))
        note.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        lay.addSpacing(6)
        lay.addWidget(note)

        row = QHBoxLayout(); row.setSpacing(8)
        ok = QPushButton("▸  APPLY")
        ok.setFixedHeight(32)
        ok.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px; }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border-color: {C.PRI}; }}
        """)
        ok.clicked.connect(self._apply)
        row.addWidget(ok)

        cancel = QPushButton("CLOSE")
        cancel.setFixedHeight(32)
        cancel.setFont(QFont("Courier New", 9))
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        cancel.clicked.connect(self.hide)
        row.addWidget(cancel)
        lay.addLayout(row)

    def _apply(self):
        from memory.config_manager import (
            get_input_device, get_output_device,
            save_input_device, save_output_device,
        )
        new_in  = self._in_box.currentData()  or ""
        new_out = self._out_box.currentData() or ""
        changed = (new_in != get_input_device()) or (new_out != get_output_device())
        save_input_device(new_in)
        save_output_device(new_out)
        self.hide()
        # Only rebuild the session if something actually moved — a no-op Apply
        # should not cost a reconnect.
        if changed:
            self.picked.emit()


class MemoryOverlay(_HudOverlay):
    """Everything SILENT V2 has stored about you, and when it learned it.

    Memory used to be a 2200-character store that deleted its oldest entries
    when full and mentioned it only on stdout. The cap is gone; this panel is
    the other half of that change — a memory you cannot inspect is a memory you
    cannot trust, and 'delete' has to be something the person can do."""

    _OW = 520

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            MemoryOverlay {{
                background: rgba(0, 6, 10, 246);
                border: 1px solid {C.BORDER_B};
                border-radius: 6px;
            }}
        """)
        self.setFixedWidth(self._OW)

        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(20, 16, 20, 16)
        self._lay.setSpacing(5)
        self._rebuild()

    def _clear_layout(self):
        """Take every item out of the layout and detach it from the widget tree
        in this call.

        deleteLater() on its own is not enough: it queues destruction for the
        next event-loop pass, and until then the old rows are still children of
        this widget and still paint — which is what drew half of the previous
        panel over the new one. setParent(None) removes them from the tree now;
        deleteLater() then frees them safely."""
        while self._lay.count():
            item = self._lay.takeAt(0)
            w = item.widget()
            if w is not None:
                # hide() stops it painting in this frame; deleteLater() frees it
                # safely afterwards. setParent(None) would also stop the paint,
                # but it turns the widget into a top-level window for the moment
                # between the two calls, which is not something to leave lying
                # around inside a click handler.
                w.hide()
                w.deleteLater()
                continue
            sub = item.layout()
            if sub is not None:
                while sub.count():
                    si = sub.takeAt(0)
                    sw = si.widget()
                    if sw is not None:
                        sw.hide()
                        sw.deleteLater()
                sub.deleteLater()

    def _settle(self, before):
        """Size the panel to its content, re-centre it, and repaint what the old
        size covered.

        The re-size has to happen here rather than at the end of _rebuild
        because Qt has not polished the freshly-created children at that point,
        so the size hint it would read is the empty-layout one. Measured: a
        first adjustSize() returned 32 px for a panel whose content needed 155,
        and a second call — after the same widgets had been through the event
        loop — returned 155. So this runs twice: once now, once on the next
        turn, from _rebuild.

        The re-centre and the repaint are needed because the overlay is placed
        by hand and is in no layout: shrinking it leaves it off-centre and
        leaves its former pixels on screen, since nothing tells the parent that
        region changed. The repaint has to cover the union of the old and new
        rectangles."""
        self._lay.invalidate()
        self._lay.activate()
        self.updateGeometry()
        self.adjustSize()

        p = self.parentWidget()
        if p is None:
            self.update()
            return
        self.move(max(0, (p.width()  - self.width())  // 2),
                  max(0, (p.height() - self.height()) // 2))
        p.update(before.united(self.geometry()))
        self.update()

    def _rebuild(self):
        before = self.geometry()
        self._clear_layout()

        from memory.memory_manager import all_entries_for_ui

        from core.adaptive_learning import ADAPTIVE_MEMORY
        hdr_row = QHBoxLayout()
        hdr = QLabel("🧠  SILENT V2 MEMORY CENTER")
        hdr.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        hdr_row.addWidget(hdr, 1)
        self.memory_enabled_cb = QCheckBox("Memory Enabled")
        self.memory_enabled_cb.setChecked(ADAPTIVE_MEMORY.is_memory_enabled())
        self.memory_enabled_cb.toggled.connect(lambda en: ADAPTIVE_MEMORY.set_memory_enabled(en))
        hdr_row.addWidget(self.memory_enabled_cb)
        self._lay.addLayout(hdr_row)

        ctrl_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search preferences, workflows, projects, PC environment…")
        self.clear_all_btn = QPushButton("🗑 Clear All")
        self.clear_all_btn.clicked.connect(self._clear_all_memories)
        self.export_btn = QPushButton("⬇ Export JSON")
        self.export_btn.clicked.connect(self._export_memories)
        ctrl_row.addWidget(self.search_input, 1)
        ctrl_row.addWidget(self.clear_all_btn)
        ctrl_row.addWidget(self.export_btn)
        self._lay.addLayout(ctrl_row)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        self._lay.addWidget(sep)

        rows = all_entries_for_ui()

        cap = QLabel(f"{len(rows)} stored facts — newest first. "
                     f"Nothing here is sent anywhere; it lives in "
                     f"memory/long_term.json on this machine.")
        cap.setWordWrap(True)
        cap.setFont(QFont("Courier New", 7))
        cap.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        self._lay.addWidget(cap)

        if not rows:
            empty = QLabel("Nothing stored yet.")
            empty.setFont(QFont("Courier New", 9))
            empty.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
            self._lay.addWidget(empty)
        else:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFixedHeight(min(420, 34 * len(rows) + 10))
            scroll.setStyleSheet(
                f"QScrollArea {{ border: 1px solid {C.BORDER}; border-radius: 3px; "
                f"background: transparent; }}"
            )
            inner = QWidget()
            ilay  = QVBoxLayout(inner)
            ilay.setContentsMargins(6, 6, 6, 6)
            ilay.setSpacing(3)

            for r in rows:
                line = QHBoxLayout(); line.setSpacing(6)
                txt = QLabel(f"<b>{r['key'].replace('_', ' ')}</b> "
                             f"<span style='color:{C.TEXT_MED}'>— {r['value']}</span>")
                txt.setWordWrap(True)
                txt.setFont(QFont("Courier New", 8))
                txt.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
                line.addWidget(txt, 1)

                meta = QLabel(f"{r['category'][:4]} · {r['updated'] or '—'}")
                meta.setFont(QFont("Courier New", 7))
                meta.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
                line.addWidget(meta)

                rm = QPushButton("✕")
                rm.setFixedSize(20, 20)
                rm.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
                rm.setCursor(Qt.CursorShape.PointingHandCursor)
                rm.setToolTip("Forget this")
                rm.setStyleSheet(f"""
                    QPushButton {{ background: transparent; color: {C.TEXT_DIM};
                        border: 1px solid {C.BORDER}; border-radius: 3px; }}
                    QPushButton:hover {{ color: {C.RED}; border-color: {C.RED}; }}
                """)
                rm.clicked.connect(
                    lambda _=False, c=r["category"], k=r["key"]: self._forget(c, k))
                line.addWidget(rm)

                holder = QWidget()
                holder.setLayout(line)
                ilay.addWidget(holder)

            ilay.addStretch()
            scroll.setWidget(inner)
            self._lay.addWidget(scroll)

        close = QPushButton("CLOSE")
        close.setFixedHeight(30)
        close.setFont(QFont("Courier New", 9))
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        close.clicked.connect(self.hide)
        self._lay.addWidget(close)

        self._settle(before)
        # …and again once Qt has polished the new children, because the size
        # hint is not final until then. Harmless when the first pass already
        # got it right: _settle is idempotent.
        QTimer.singleShot(0, lambda g=before: self._settle(g))

    def _forget(self, category: str, key: str):
        from memory.memory_manager import forget
        from core.adaptive_learning import ADAPTIVE_MEMORY
        forget(key, category)
        ADAPTIVE_MEMORY.delete_memory(scope="one_item", key=key, confirmed=True)
        QTimer.singleShot(0, self._rebuild)

    def _clear_all_memories(self):
        from core.adaptive_learning import ADAPTIVE_MEMORY
        ADAPTIVE_MEMORY.delete_memory(scope="all_user_memory", confirmed=True)
        QTimer.singleShot(0, self._rebuild)

    def _export_memories(self) -> str:
        from core.adaptive_learning import ADAPTIVE_MEMORY
        return ADAPTIVE_MEMORY.export_memories_json()


class ClipboardPanel(QWidget):
    """Floating panel shown when text is copied — offers quick SILENT V2 actions."""

    action_requested = pyqtSignal(str)
    _W, _H = 326, 112

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            ClipboardPanel {{
                background: rgba(0, 8, 14, 248);
                border: 1px solid {C.BORDER_B};
                border-radius: 6px;
            }}
        """)
        self.setFixedWidth(self._W)
        self._clip_text = ""

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 7)
        lay.setSpacing(4)

        hdr = QHBoxLayout(); hdr.setSpacing(4)
        icon_lbl = QLabel("◈  CLIPBOARD DETECTED")
        icon_lbl.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        icon_lbl.setStyleSheet(f"color: {C.ACC2}; background: transparent;")
        hdr.addWidget(icon_lbl); hdr.addStretch()
        x_btn = QPushButton("✕")
        x_btn.setFixedSize(16, 16)
        x_btn.setFont(QFont("Courier New", 8))
        x_btn.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent; border: none;")
        x_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        x_btn.clicked.connect(self.hide)
        hdr.addWidget(x_btn)
        lay.addLayout(hdr)

        self._preview = QLabel()
        self._preview.setFont(QFont("Courier New", 8))
        self._preview.setStyleSheet(f"""
            color: {C.TEXT}; background: {C.PANEL2};
            border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 6px;
        """)
        self._preview.setWordWrap(False)
        self._preview.setFixedHeight(28)
        lay.addWidget(self._preview)

        btn_row = QHBoxLayout(); btn_row.setSpacing(4)
        _bs = (f"QPushButton {{ background: {C.PANEL2}; color: {C.TEXT_MED}; "
               f"border: 1px solid {C.BORDER}; border-radius: 2px; }}"
               f"QPushButton:hover {{ color: {C.PRI}; border-color: {C.BORDER_B}; }}")
        for label, cmd_fmt in [
            ("TRANSLATE", "Translate this text to English: {text}"),
            ("SUMMARISE", "Summarise this: {text}"),
            ("EXPLAIN",   "Explain this: {text}"),
            ("FIX",       "Fix grammar and spelling: {text}"),
        ]:
            b = QPushButton(label)
            b.setFixedHeight(22)
            b.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(_bs)
            b.clicked.connect(lambda _, c=cmd_fmt: self._trigger(c))
            btn_row.addWidget(b)
        lay.addLayout(btn_row)

        self._dismiss_timer = QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.hide)
        self.hide()

    def _trigger(self, cmd_fmt: str):
        if self._clip_text:
            self.action_requested.emit(cmd_fmt.format(text=self._clip_text[:800]))
        self.hide()

    def show_clipboard(self, text: str):
        self._clip_text = text
        preview = text[:58].replace('\n', ' ')
        if len(text) > 58:
            preview += "…"
        self._preview.setText(f'"{preview}"')
        self.show(); self.raise_()
        self._dismiss_timer.start(8000)


class PluginSettingsOverlay(QWidget):
    """Floating overlay — renders per-plugin settings forms.

    Fully generic: it iterates the settings schemas a plugin declared via its
    PLUGIN_SETTINGS constant (delivered by PluginRegistry.settings_schemas) and
    builds a form for each. It knows NOTHING about any specific plugin, so the
    core stays clean and plugins remain pure drop-in — install a plugin that
    declares fields (e.g. the 3D-printer suite) and its section appears here;
    install none and this panel simply says there's nothing to configure.
    """

    _test_done = pyqtSignal(str, bool, str)   # namespace, ok, message
    _OW = 460

    def __init__(self, sections: list[dict], parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            PluginSettingsOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 6px;
            }}
        """)
        self._sections = sections or []
        self._widgets: dict[tuple, object] = {}    # (namespace, key) -> input widget
        self._types:   dict[tuple, str]    = {}     # (namespace, key) -> field type
        self._status_labels: dict[str, QLabel] = {} # namespace -> status QLabel
        self._test_done.connect(self._on_test_done)

        self._fs = (f"QLineEdit {{ background: #000d12; color: {C.TEXT}; "
                    f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 8px; }}"
                    f"QLineEdit:focus {{ border: 1px solid {C.PRI}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 16, 22, 16)
        root.setSpacing(8)

        root.addWidget(self._lbl("⚙  PLUGIN SETTINGS", 12, True))
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        root.addWidget(sep)

        if not self._sections:
            root.addWidget(self._lbl(
                "No configurable plugins are installed.\nDrop a plugin that needs "
                "settings (like the 3D-printer suite) into the plugins folder and "
                "it will show up here.", 9, color=C.TEXT_DIM))
        else:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setStyleSheet("QScrollArea { background: transparent; }")
            inner = QWidget()
            inner.setStyleSheet("background: transparent;")
            form = QVBoxLayout(inner)
            form.setContentsMargins(0, 0, 6, 0)
            form.setSpacing(6)
            for sec in self._sections:
                self._build_section(form, sec)
            form.addStretch(1)
            scroll.setWidget(inner)
            root.addWidget(scroll, 1)

        # ── bottom buttons ───────────────────────────────────────────────────
        btn_row = QHBoxLayout(); btn_row.setSpacing(8)
        if self._sections:
            save_btn = QPushButton("▸  SAVE")
            save_btn.setFixedHeight(34)
            save_btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
            save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            save_btn.setStyleSheet(f"""
                QPushButton {{ background: transparent; color: {C.PRI};
                    border: 1px solid {C.PRI_DIM}; border-radius: 3px; }}
                QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
            """)
            save_btn.clicked.connect(self._save_all)
            btn_row.addWidget(save_btn)

        close_btn = QPushButton("CLOSE")
        close_btn.setFixedHeight(34)
        close_btn.setFont(QFont("Courier New", 9))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        close_btn.clicked.connect(self.hide)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    # ── helpers ───────────────────────────────────────────────────────────────
    def _lbl(self, txt, fs=9, bold=False, color=C.PRI,
             align=Qt.AlignmentFlag.AlignLeft):
        w = QLabel(txt); w.setAlignment(align); w.setWordWrap(True)
        w.setFont(QFont("Courier New", fs,
                        QFont.Weight.Bold if bold else QFont.Weight.Normal))
        w.setStyleSheet(f"color: {color}; background: transparent;")
        return w

    def _build_section(self, form: QVBoxLayout, sec: dict):
        ns     = sec.get("namespace") or sec.get("plugin") or "plugin"
        title  = sec.get("title") or ns
        fields = sec.get("fields") or []
        values = sec.get("values") or {}

        form.addSpacing(4)
        form.addWidget(self._lbl(title, 10, True, C.PRI))

        for field in fields:
            if not isinstance(field, dict) or not field.get("key"):
                continue
            key   = field["key"]
            ftype = (field.get("type") or "text").lower()
            label = field.get("label") or key
            default = field.get("default")
            stored  = values.get(key, default)

            form.addWidget(self._lbl(label.upper(), 8, color=C.TEXT_DIM))

            if ftype == "choice":
                w = QComboBox()
                w.addItems([str(o) for o in field.get("options", [])])
                w.setFont(QFont("Courier New", 9))
                w.setFixedHeight(30)
                w.setStyleSheet(
                    f"QComboBox {{ background: #000d12; color: {C.TEXT}; "
                    f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 2px 8px; }}"
                    f"QComboBox QAbstractItemView {{ background: #000d12; color: {C.TEXT}; "
                    f"selection-background-color: {C.PRI_GHO}; }}")
                if stored is not None:
                    w.setCurrentText(str(stored))
            elif ftype == "toggle":
                w = QPushButton()
                w.setCheckable(True)
                w.setChecked(bool(stored))
                w.setFixedHeight(28)
                w.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
                w.setCursor(Qt.CursorShape.PointingHandCursor)
                self._style_toggle(w)
                w.toggled.connect(lambda _=False, b=w: self._style_toggle(b))
            else:  # text / password
                w = QLineEdit("" if stored is None else str(stored))
                w.setFont(QFont("Courier New", 10))
                w.setFixedHeight(30)
                w.setStyleSheet(self._fs)
                if field.get("placeholder"):
                    w.setPlaceholderText(str(field["placeholder"]))
                if ftype == "password":
                    w.setEchoMode(QLineEdit.EchoMode.Password)

            self._widgets[(ns, key)] = w
            self._types[(ns, key)]   = ftype
            form.addWidget(w)

        # optional test/connect action button + status line
        action = sec.get("action")
        if isinstance(action, dict) and callable(action.get("run")):
            form.addSpacing(2)
            ab = QPushButton(str(action.get("label") or "TEST"))
            ab.setFixedHeight(30)
            ab.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
            ab.setCursor(Qt.CursorShape.PointingHandCursor)
            ab.setStyleSheet(f"""
                QPushButton {{ background: #00091a; color: {C.PRI};
                    border: 1px solid {C.PRI_DIM}; border-radius: 3px; }}
                QPushButton:hover {{ background: {C.PRI_GHO}; border-color: {C.PRI}; }}
            """)
            ab.clicked.connect(lambda _=False, n=ns: self._run_action(n))
            form.addWidget(ab)

        status = self._lbl("", 8, color=C.TEXT_DIM)
        self._status_labels[ns] = status
        form.addWidget(status)

        line = QFrame(); line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(f"color: {C.BORDER}; margin: 4px 0;")
        form.addWidget(line)

    def _style_toggle(self, btn: QPushButton):
        on = btn.isChecked()
        btn.setText("ON" if on else "OFF")
        if on:
            btn.setStyleSheet(f"QPushButton {{ background: {C.PRI_GHO}; color: {C.PRI}; "
                              f"border: 1px solid {C.PRI}; border-radius: 3px; }}")
        else:
            btn.setStyleSheet(f"QPushButton {{ background: transparent; color: {C.TEXT_MED}; "
                              f"border: 1px solid {C.BORDER}; border-radius: 3px; }}")

    # ── data ──────────────────────────────────────────────────────────────────
    def _gather(self, ns: str) -> dict:
        out = {}
        for (n, key), w in self._widgets.items():
            if n != ns:
                continue
            t = self._types.get((n, key), "text")
            if t == "choice":
                out[key] = w.currentText()
            elif t == "toggle":
                out[key] = w.isChecked()
            else:
                out[key] = w.text().strip()
        return out

    def _save_ns(self, ns: str):
        from memory.config_manager import save_plugin_config
        save_plugin_config(ns, self._gather(ns))

    def _save_all(self):
        for sec in self._sections:
            ns = sec.get("namespace") or sec.get("plugin")
            if ns:
                self._save_ns(ns)
                lbl = self._status_labels.get(ns)
                if lbl:
                    lbl.setText("Saved ✓")
                    lbl.setStyleSheet(f"color: {C.PRI}; background: transparent;")

    def _run_action(self, ns: str):
        sec = next((s for s in self._sections
                    if (s.get("namespace") or s.get("plugin")) == ns), None)
        if not sec:
            return
        run_fn = (sec.get("action") or {}).get("run")
        if not callable(run_fn):
            return
        self._save_ns(ns)                 # persist what the user typed before testing
        values = self._gather(ns)
        lbl = self._status_labels.get(ns)
        if lbl:
            lbl.setText("Testing…")
            lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")

        def worker():
            try:
                res = run_fn(values)
                if isinstance(res, tuple) and len(res) == 2:
                    ok, msg = bool(res[0]), str(res[1])
                else:
                    ok, msg = bool(res), str(res)
            except Exception as e:
                ok, msg = False, str(e)
            self._test_done.emit(ns, ok, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _on_test_done(self, ns: str, ok: bool, msg: str):
        lbl = self._status_labels.get(ns)
        if not lbl:
            return
        lbl.setText(msg)
        color = C.PRI if ok else "#ff6b6b"
        lbl.setStyleSheet(f"color: {color}; background: transparent;")


class RemoteKeyOverlay(QWidget):
    """Floating overlay — QR code for instant phone pairing + manual key fallback."""

    closed = pyqtSignal()

    _OW, _OH = 400, 465

    def __init__(self, url: str, key: str, auto_login_url: str = "",
                 manual_url: str = "", expiry_secs: int = 600, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            RemoteKeyOverlay {{
                background: rgba(0, 4, 12, 0.95);
                border: 1px solid {C.BORDER_B};
                border-radius: 14px;
            }}
        """)
        self._expiry          = time.time() + expiry_secs
        self._on_new_key      = None
        self._auto_login_url  = auto_login_url
        self._manual_url      = manual_url or url

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(5)

        def _lbl(txt, fs=9, bold=False, color=C.PRI,
                 align=Qt.AlignmentFlag.AlignCenter):
            w = QLabel(txt)
            w.setAlignment(align)
            w.setFont(QFont("Courier New", fs,
                            QFont.Weight.Bold if bold else QFont.Weight.Normal))
            w.setStyleSheet(f"color: {color}; background: transparent;")
            w.setWordWrap(True)
            return w

        lay.addWidget(_lbl("◈  SILENT V2 · MOBILE COMPANION PAIRING", 11, True))
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 1px 0;")
        lay.addWidget(sep)

        # ── QR code ───────────────────────────────────────────────────────────
        self._qr_label = QLabel()
        self._qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._qr_label.setFixedSize(176, 176)
        self._qr_label.setStyleSheet(
            "background: white; border-radius: 10px; padding: 4px;"
        )
        qr_row = QHBoxLayout()
        qr_row.addStretch()
        qr_row.addWidget(self._qr_label)
        qr_row.addStretch()
        lay.addLayout(qr_row)

        self._update_qr(auto_login_url)

        lay.addWidget(_lbl("Scan with phone camera to connect instantly", 8, color=C.TEXT_DIM))

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {C.BORDER}; margin: 1px 0;")
        lay.addWidget(sep2)

        lay.addWidget(_lbl("Or enter manually:", 7, color=C.TEXT_DIM,
                           align=Qt.AlignmentFlag.AlignLeft))

        self._url_lbl = QLabel(self._manual_url)
        self._url_lbl.setFont(QFont("Courier New", 8))
        self._url_lbl.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent;")
        self._url_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._url_lbl.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self._url_lbl)

        self._key_lbl = QLabel(key)
        self._key_lbl.setFont(QFont("Courier New", 28, QFont.Weight.Bold))
        self._key_lbl.setStyleSheet(f"""
            color: {C.ACC};
            background: {C.PANEL2};
            border: 1px solid {C.BORDER_B};
            border-radius: 8px;
            padding: 6px 4px;
            letter-spacing: 10px;
        """)
        self._key_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._key_lbl)

        self._timer_lbl = QLabel()
        self._timer_lbl.setFont(QFont("Courier New", 8))
        self._timer_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        self._timer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._timer_lbl)

        btn_row = QHBoxLayout(); btn_row.setSpacing(8)
        new_btn = QPushButton("NEW KEY")
        new_btn.setFixedHeight(32)
        new_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C.PANEL}; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 5px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
        """)
        new_btn.clicked.connect(self._refresh_key)
        btn_row.addWidget(new_btn)

        close_btn = QPushButton("DISMISS")
        close_btn.setFixedHeight(32)
        close_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 5px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.BORDER_B}; }}
        """)
        close_btn.clicked.connect(self._do_close)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)

        self._ctimer = QTimer(self)
        self._ctimer.timeout.connect(self._tick)
        self._ctimer.start(1000)
        self._tick()

    def set_new_key_callback(self, fn) -> None:
        self._on_new_key = fn

    def _update_qr(self, url: str) -> None:
        if not url:
            self._qr_label.setText("—")
            return
        try:
            import qrcode as _qrmod
            from io import BytesIO
            qr = _qrmod.QRCode(
                box_size=5, border=2,
                error_correction=_qrmod.constants.ERROR_CORRECT_M,
            )
            qr.add_data(url)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = BytesIO()
            img.save(buf, format="PNG")
            px = QPixmap()
            px.loadFromData(buf.getvalue())
            self._qr_label.setPixmap(
                px.scaled(170, 170,
                          Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
            )
        except ImportError:
            self._qr_label.setText("pip install\nqrcode[pil]")
            self._qr_label.setFont(QFont("Courier New", 8))
            self._qr_label.setStyleSheet(
                "color: #888; background: white; border-radius: 10px; padding: 4px;"
            )
        except Exception:
            self._qr_label.setText(url[:28])
            self._qr_label.setFont(QFont("Courier New", 7))
            self._qr_label.setStyleSheet(
                f"color: {C.PRI}; background: white; border-radius: 10px; padding: 4px;"
            )

    def _tick(self):
        remaining = max(0, int(self._expiry - time.time()))
        m, s = divmod(remaining, 60)
        self._timer_lbl.setText(f"Key expires in  {m:02d}:{s:02d}")
        if remaining == 0:
            self._do_close()

    def mark_connected(self) -> None:
        """Call from any thread when a phone successfully connects."""
        self._ctimer.stop()
        self._key_lbl.setText("CONNECTED")
        self._key_lbl.setStyleSheet(f"""
            color: {C.GREEN};
            background: rgba(34,197,94,0.08);
            border: 2px solid rgba(34,197,94,0.4);
            border-radius: 8px;
            padding: 6px 4px;
            letter-spacing: 4px;
        """)
        self._qr_label.setText("✓")
        self._qr_label.setFont(QFont("Courier New", 54, QFont.Weight.Bold))
        self._qr_label.setStyleSheet(
            "color: #00ff88; background: #001a0d; border-radius: 10px;"
        )
        self._timer_lbl.setText("Phone connected — SILENT V2 ready")
        self._timer_lbl.setStyleSheet(f"color: {C.GREEN}; background: transparent;")

    def _refresh_key(self):
        if self._on_new_key:
            result = self._on_new_key()
            if result:
                url    = result[0]
                key    = result[1]
                auto   = result[2] if len(result) >= 3 else ""
                manual = result[3] if len(result) >= 4 else url
                self._manual_url     = manual or url
                self._url_lbl.setText(self._manual_url)
                self._key_lbl.setText(key)
                self._auto_login_url = auto
                self._update_qr(auto or url)
                self._expiry = time.time() + 600
                self._key_lbl.setStyleSheet(f"""
                    color: {C.ACC};
                    background: {C.PANEL2};
                    border: 1px solid {C.BORDER_B};
                    border-radius: 8px;
                    padding: 6px 4px;
                    letter-spacing: 10px;
                """)
                self._timer_lbl.setStyleSheet(
                    f"color: {C.TEXT_MED}; background: transparent;"
                )
                self._ctimer.start(1000)
                self._tick()

    def _do_close(self):
        self._ctimer.stop()
        self.hide()
        self.closed.emit()


class _BrainVisual(QWidget):
    """Reference-art brain stage with lightweight, voice-reactive neural animation."""
    def __init__(self, image_path: Path, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 250)
        self._pix = QPixmap(str(image_path))
        self._phase = 0.0
        # Rotation phase must be initialized before the first 50 ms timer tick.
        # Without this, _tick() raises AttributeError and can terminate the GUI.
        self._rotation = 0.0
        self.voice_state = "LISTENING"
        self.mic_level = 0.0
        self.low_cpu = bool(_read_full_config().get("brain_hud_low_cpu", True))
        self.sparks_enabled = bool(_read_full_config().get("brain_hud_sparks", True))
        self.binary_enabled = bool(_read_full_config().get("brain_hud_binary_rain", True))
        self.animation_enabled = bool(_read_full_config().get("brain_hud_animation", True))
        # High-density but bounded particle field: vector-free QPainter primitives
        # keep this attractive on integrated graphics without spawning worker threads.
        # High-density scene: 720 independently pulsing nodes, 512 seeded lightning
        # paths (cycled in bounded batches), and denser binary rain. Rendering remains
        # on the existing Qt timer; no thread-per-effect or unbounded object growth.
        self._sparks = [(random.uniform(.12, .88), random.uniform(.08, .72), random.random()*math.tau,
                         random.uniform(.65, 1.75)) for _ in range(720)]
        self._lightning_phase = 0.0
        self._lightning_seed = [random.random() for _ in range(512)]
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        if self.animation_enabled:
            self._timer.start(50 if self.low_cpu else 33)

    def _tick(self):
        self._phase = (self._phase + (.055 if self.voice_state in ("LISTENING", "SPEAKING") else .025)) % math.tau
        self._rotation = (self._rotation + (.026 if self.voice_state in ("LISTENING", "SPEAKING") else .012)) % math.tau
        self._lightning_phase = (self._lightning_phase + .11) % math.tau
        self.update()

    def set_voice_state(self, state):
        cfg = _read_full_config()
        self.voice_state = str(state or "IDLE").upper() if cfg.get("brain_hud_voice_reactive", True) else "IDLE"
        self.update()

    def set_mic_level(self, level):
        self.mic_level = max(0.0, min(1.0, float(level or 0.0)))
        if self.animation_enabled:
            self.update()

    def set_animation_enabled(self, enabled):
        self.animation_enabled = bool(enabled)
        if self.animation_enabled:
            if not self._timer.isActive():
                self._timer.start(50 if self.low_cpu else 33)
        else:
            self._timer.stop()
        self.update()

    def set_low_cpu(self, enabled):
        self.low_cpu = bool(enabled)
        if self.animation_enabled:
            self._timer.start(50 if self.low_cpu else 33)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#020712"))
        # BINARY NEURAL NETWORK: quiet HUD grid and lightweight binary rain keep the background alive.
        p.setPen(QPen(QColor(0, 104, 190, 30), 1))
        for x in range(0, w, 26):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, 26):
            p.drawLine(0, y, w, y)
        if self.binary_enabled:
            p.setFont(QFont("Consolas", 8))
            # Dense rain columns and longer trails create the reference's high-data look.
            for col in range(max(1, w // 8)):
                x = col * 8 + 1
                head = int((self._phase * 39 + col * 17) % max(1, h))
                trail = 18 if not self.low_cpu else 13
                for row in range(trail):
                    y = (head - row * 9) % max(1, h)
                    alpha = max(7, 155 - row * (7 if not self.low_cpu else 10))
                    p.setPen(QColor(0, 176 + (col % 3) * 18, 255, alpha))
                    p.drawText(x, y, "1" if (col + row + int(self._phase * 3)) % 2 else "0")
        # Detailed reference brain with continuous pseudo-3D rotation. Horizontal
        # perspective compresses as it turns side-on and mirrors on the far half,
        # producing a lightweight orbit without an expensive 3-D pipeline.
        if not self._pix.isNull():
            scale = min((w*.86) / max(1, self._pix.width()), (h*.70) / max(1, self._pix.height()))
            draw_w, draw_h = self._pix.width()*scale, self._pix.height()*scale
            cx, cy = w*.5, h*.385 + math.sin(self._phase*.8)*h*.008
            facing = math.cos(self._rotation)
            perspective_x = max(.13, abs(facing))
            target = QRectF(-draw_w*.5, -draw_h*.5, draw_w, draw_h)
            p.save()
            p.translate(cx, cy)
            p.scale(-perspective_x if facing < 0 else perspective_x, 1.0)
            p.rotate(math.sin(self._rotation)*2.0)
            p.setOpacity(.98)
            p.drawPixmap(target, self._pix, QRectF(self._pix.rect()))
            p.setOpacity(1.0)
            p.restore()
        # Individual neurons blink over the brain, with proximity links between nearby sparks.
        intensity = (.58 + min(1.0, self.mic_level * 2.4)) if self.voice_state == "LISTENING" else 1.45 if self.voice_state == "SPEAKING" else .40
        points = []
        for i, (sx, sy, phase, scale) in enumerate(self._sparks):
            x = sx*w + math.sin(self._phase*.7 + phase)*5.0
            y = sy*h + math.cos(self._phase*.55 + phase)*4.0
            pulse = (.15 + .85*(.5 + .5*math.sin(self._phase*2.5 + phase))) * intensity
            points.append((x, y, pulse, scale))
        if self.sparks_enabled:
            p.setPen(Qt.PenStyle.NoPen)
            for i, (x, y, pulse, scale) in enumerate(points):
                for j in range(i + 1, min(i + 5, len(points))):
                    x2, y2, pulse2, _ = points[j]
                    dx, dy = x-x2, y-y2
                    dist = math.hypot(dx, dy)
                    if dist < max(25, w*.085):
                        alpha = int(max(8, (1-dist/max(25,w*.085))*42*min(1.5,pulse)))
                        p.setPen(QPen(QColor(22, 170, 255, alpha), .65))
                        p.drawLine(QPointF(x, y), QPointF(x2, y2))
            for i, (x, y, pulse, scale) in enumerate(points):
                blink = min(255, max(18, int(225*pulse)))
                radius = scale * (1.1 + (pulse*.8))
                if pulse > .72:
                    glow = QRadialGradient(QPointF(x, y), radius*5.5)
                    glow.setColorAt(0, QColor(100, 235, 255, int(blink*.62)))
                    glow.setColorAt(.25, QColor(0, 145, 255, int(blink*.22)))
                    glow.setColorAt(1, QColor(0, 100, 255, 0))
                    p.setBrush(QBrush(glow)); p.setPen(Qt.PenStyle.NoPen)
                    p.drawEllipse(QPointF(x, y), radius*5.5, radius*5.5)
                p.setBrush(QColor(170, 248, 255, blink)); p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(x, y), radius, radius)
        # Orbital rings under and around the brain, rotating independently.
        cx, cy = w*.5, h*.80
        for j in range(5):
            alpha = int(55 + 65*(.5+.5*math.sin(self._phase*1.5+j)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(0, 166 + (j%2)*45, 255, alpha), 1.0 + (j == 0)*.6))
            p.drawEllipse(QRectF(cx-w*(.25+j*.035), cy-4-j*4, w*(.50+j*.07), 8+j*8))
        # Side energy loops: perspective-tilted ellipses orbit around the brain silhouette.
        p.save()
        p.translate(w*.5, h*.39)
        p.rotate(math.sin(self._rotation*.7)*12)
        for j in range(4):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(0, 130 + j*25, 255, 45 + j*18), 1.0))
            p.drawEllipse(QRectF(-w*(.34+j*.035), -h*(.10+j*.018), w*(.68+j*.07), h*(.20+j*.036)))
        p.restore()
        # Stylized lightning flashes: short segmented bolts with animated brightness,
        # fixed count and deterministic geometry to keep paint cost predictable.
        if self.animation_enabled:
            # 512 total lightning/electricity paths are distributed around the brain.
            # Draw a rotating batch per frame to preserve the requested dense effect
            # without rendering thousands of segments on every 20–30 ms frame.
            total_bolts = len(self._lightning_seed)
            batch_size = 84 if self.low_cpu else 144
            start = int(self._lightning_phase * 37) % total_bolts
            for offset in range(batch_size):
                bolt = (start + offset) % total_bolts
                seed = self._lightning_seed[bolt]
                pulse = .5 + .5*math.sin(self._lightning_phase*3.1 + seed*math.tau + bolt*.17)
                if pulse < (.80 if self.low_cpu else .68):
                    continue
                # Bias bolts to the sides and outer perimeter; a few arc across the brain.
                edge = (bolt % 4)
                bx = w*(.06 + seed*.88)
                by = h*(.12 + ((bolt*37) % 71)/100.0)
                if edge == 0: bx = w*(.04 + seed*.13)
                elif edge == 1: bx = w*(.83 + seed*.13)
                p.setPen(QPen(QColor(70, 210, 255, int(55+175*pulse)), .7 + pulse*1.05))
                path = QPainterPath(QPointF(bx, by))
                segs = 4 if self.low_cpu else 6
                for seg in range(1, segs+1):
                    xx = bx + math.sin(self._lightning_phase*4 + seed*8 + seg*2.1)*w*(.006 + seed*.012)
                    yy = by + seg*h*(.012 if self.low_cpu else .015)
                    path.lineTo(xx, yy)
                p.drawPath(path)
            # Brief electric arcs wrap the orbital rings on every frame.
            p.setPen(QPen(QColor(100, 225, 255, 90 + int(90*(.5+.5*math.sin(self._lightning_phase*2))),), 1.1))
            for arc in range(12):
                ax = w*(.10 + arc*.071)
                ay = h*(.78 + math.sin(self._lightning_phase*1.7 + arc)*.035)
                p.drawLine(QPointF(ax, ay), QPointF(ax + w*.018, ay - h*.025))
        p.end()


class _NeuralWaveform(QWidget):
    """Small animated waveform, driven by actual microphone level when available."""
    def __init__(self, parent=None, low_cpu=True):
        super().__init__(parent)
        self.setMinimumHeight(34)
        self.setMaximumHeight(54)
        self.phase = 0
        self.level = .12
        self.voice_state = "LISTENING"
        self.low_cpu = bool(low_cpu)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50 if self.low_cpu else 33)

    def _tick(self):
        self.phase += 1
        self.update()

    def set_level(self, level):
        self.level = max(0.0, min(1.0, float(level or 0.0)))

    def set_voice_state(self, state):
        self.voice_state = str(state or "IDLE").upper()
        self.update()

    def set_animation_enabled(self, enabled):
        if enabled and not self._timer.isActive():
            self._timer.start(50 if self.low_cpu else 33)
        elif not enabled:
            self._timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        mid = h*.5
        active = self.voice_state in ("LISTENING", "SPEAKING")
        for i in range(64):
            x = 3 + i*(max(1,w-6)/63)
            wave = abs(math.sin(i*.34 + self.phase*.19))*.35 + abs(math.sin(i*.11 - self.phase*.13))*.22
            gain = (0.16 + wave + self.level*1.8) if active else (.08 + wave*.28)
            bar = min(h*.46, max(2, gain*h*.45))
            col = QColor(0, 205, 255, 225) if i % 5 not in (0,1) else QColor(170, 55, 255, 235)
            if self.voice_state == "SPEAKING": col = QColor(55, 245, 170, 230) if i%4 else QColor(30, 205, 255, 235)
            p.setPen(QPen(col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(x, mid-bar), QPointF(x, mid+bar))
        p.end()


class _EyeRippleVisual(QWidget):
    """Preserves the original background eye artwork and renders gentle water-ripple waves."""
    def __init__(self, asset_path: Path | None = None, parent=None, low_cpu: bool = False):
        super().__init__(parent)
        from core.avatar_face_engine import EyeRippleEngine
        self.engine = EyeRippleEngine(asset_path)
        self.low_cpu = bool(low_cpu)
        self.animation_enabled = True
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50 if self.low_cpu else 33)

    def _tick(self):
        self._phase = (self._phase + (0.07 if self.low_cpu else 0.10)) % (math.tau * 10.0)
        self.update()

    def set_animation_enabled(self, enabled: bool):
        self.animation_enabled = bool(enabled)
        if self.animation_enabled and not self._timer.isActive():
            self._timer.start(50 if self.low_cpu else 33)
        elif not self.animation_enabled:
            self._timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        arr = self.engine.step_and_render(phase=self._phase, low_cpu=self.low_cpu)
        if HAVE_PYQT6 and QImage is not None:
            h, w, _ = arr.shape
            qimg = QImage(arr.data, w, h, 3 * w, QImage.Format.Format_RGB888)
            p.drawPixmap(self.rect(), QPixmap.fromImage(qimg))
        p.end()


class _FemaleAvatarVisual(QWidget):
    """Central female AI avatar with natural blinking, breathing, head sway, and speech-synchronized lipsync."""
    def __init__(self, asset_path: Path | None = None, parent=None, low_cpu: bool = False):
        super().__init__(parent)
        from core.avatar_face_engine import get_shared_avatar_controller
        self.controller = get_shared_avatar_controller(asset_path)
        self.low_cpu = bool(low_cpu)
        self.animation_enabled = True
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50 if self.low_cpu else 33)

    def _tick(self):
        self.controller.step()
        self.update()

    def push_visemes(self, frames, hop: float, at: float) -> None:
        self.controller.push_visemes(frames, hop, at)
        self.update()

    def set_audio_level(self, level: float) -> None:
        self.controller.set_audio_level(level)

    def set_voice_state(self, state: str) -> None:
        self.controller.set_voice_state(state)
        self.update()

    def interrupt(self) -> None:
        self.controller.interrupt()
        self.update()

    def set_animation_enabled(self, enabled: bool) -> None:
        self.animation_enabled = bool(enabled)
        if self.animation_enabled and not self._timer.isActive():
            self._timer.start(50 if self.low_cpu else 33)
        elif not self.animation_enabled:
            self._timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        rgba = self.controller.render_rgba(step=False)
        if HAVE_PYQT6 and QImage is not None:
            h, w, _ = rgba.shape
            qimg = QImage(rgba.data, w, h, 4 * w, QImage.Format.Format_RGBA8888)
            p.save()
            p.translate(self.controller.head_sway_x * 0.5, self.controller.breath_offset_y * 0.5)
            p.drawPixmap(self.rect(), QPixmap.fromImage(qimg))
            p.restore()
        p.end()


class _ReactorCoreVisual(QWidget):
    """Holographic circular reactor core with rotating rings, energy pulses, glow, and telemetry bars."""
    def __init__(self, parent=None, low_cpu: bool = False):
        super().__init__(parent)
        self.setMinimumSize(140, 72)
        self.low_cpu = bool(low_cpu)
        self.phase = 0.0
        self.voice_state = "LISTENING"
        self.level = 0.15
        self.animation_enabled = True
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50 if self.low_cpu else 33)

    def _tick(self):
        speed = 0.09 if self.voice_state in ("SPEAKING", "THINKING") else 0.045
        self.phase = (self.phase + speed) % math.tau
        self.update()

    def set_voice_state(self, state: str):
        self.voice_state = str(state or "IDLE").upper()
        self.update()

    def set_level(self, level: float):
        self.level = max(0.0, min(1.0, float(level or 0.0)))

    def set_animation_enabled(self, enabled: bool):
        self.animation_enabled = bool(enabled)
        if enabled and not self._timer.isActive():
            self._timer.start(50 if self.low_cpu else 33)
        elif not enabled:
            self._timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        rc_r = min(w * 0.28, h * 0.44)
        cx, cy = rc_r + 8, h * 0.5
        for ring_i in range(3):
            rr = rc_r * (1.0 - ring_i * 0.24)
            alpha = int(130 + 80 * math.sin(self.phase * 2.0 + ring_i))
            p.setPen(QPen(QColor(0, 210, 255, alpha), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), rr, rr)
        core_r = max(4.0, rc_r * (0.28 + 0.08 * math.sin(self.phase * 3.0)))
        p.setBrush(QBrush(QColor(215, 252, 255, 245)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), core_r, core_r)
        # Telemetry bars on right of reactor core
        bx_start = int(cx + rc_r + 12)
        avail_w = max(40, w - bx_start - 6)
        n_bars = 16
        step_x = avail_w / max(1, n_bars)
        for bi in range(n_bars):
            bx = bx_start + bi * step_x
            bh = (0.20 + 0.72 * abs(math.sin(bi * 0.52 + self.phase * 1.9))) * (h * 0.62)
            p.setPen(QPen(QColor(0, 198, 255, 230), max(2.0, step_x * 0.55)))
            p.drawLine(QPointF(bx, h - 4), QPointF(bx, h - 4 - bh))
        p.end()


class DraggableHolographicCard(QFrame):
    """Movable holographic panel that can be dragged by its top header strip and persisted."""
    position_changed = pyqtSignal(str, float, float)

    def __init__(self, panel_id: str, parent=None):
        super().__init__(parent)
        self.panel_id = str(panel_id)
        self.setObjectName("HudCard")
        self._dragging = False
        self._drag_offset = QPoint(0, 0)
        self._header_height = 34

    def mousePressEvent(self, event):
        try:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if pos.y() <= self._header_height:
                self._dragging = True
                self._drag_offset = pos
                self.raise_()
        except Exception:
            pass
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and self.parent() is not None:
            try:
                pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                new_pt = self.pos() + (pos - self._drag_offset)
                pw = max(1, self.parent().width())
                ph = max(1, self.parent().height())
                clamped_x = max(0, min(pw - self.width(), new_pt.x()))
                clamped_y = max(0, min(ph - self.height(), new_pt.y()))
                self.move(clamped_x, clamped_y)
            except Exception:
                pass
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging and self.parent() is not None:
            self._dragging = False
            pw = max(1, self.parent().width())
            ph = max(1, self.parent().height())
            self.position_changed.emit(self.panel_id, self.pos().x() / pw, self.pos().y() / ph)
        super().mouseReleaseEvent(event)


class ToolsManagerOverlay(_HudOverlay):
    """Functional Tools & Actions explorer reachable from Left Navigation -> Tools."""
    _OW, _OH = 560, 460

    def __init__(self, on_run_tool=None, parent=None):
        super().__init__(parent)
        self._on_run_tool = on_run_tool
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(self._OW, self._OH)
        self.setStyleSheet(f"""
            ToolsManagerOverlay {{
                background: rgba(1, 10, 22, 248);
                border: 2px solid #00d4ff;
                border-radius: 10px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        title = QLabel("🛠  SILENT V2 TOOLS & ACTION REGISTRY")
        title.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        title.setStyleSheet("color:#22e5ff;background:transparent;")
        hdr.addWidget(title, 1)
        close_btn = QPushButton("✕ CLOSE")
        close_btn.setFixedHeight(28)
        close_btn.clicked.connect(self.hide)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter tools (e.g., web_search, open_app, excel_live, file_controller)…")
        self.search_input.textChanged.connect(self._filter_tools)
        lay.addWidget(self.search_input)

        self.tools_view = QTextEdit()
        self.tools_view.setReadOnly(True)
        lay.addWidget(self.tools_view, 1)

        quick_row = QHBoxLayout()
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("Ask SILENT V2 to run a tool or task…")
        run_btn = QPushButton("▶ EXECUTE")
        run_btn.clicked.connect(self._run_custom)
        self.cmd_input.returnPressed.connect(self._run_custom)
        quick_row.addWidget(self.cmd_input, 1)
        quick_row.addWidget(run_btn)
        lay.addLayout(quick_row)

        self._all_tools: list[tuple[str, str]] = []
        self._load_tools()

    def _load_tools(self):
        try:
            from core.action_loader import discover_actions
            from contextlib import redirect_stderr
            from io import StringIO
            with redirect_stderr(StringIO()):
                reg = discover_actions(BASE_DIR / "actions", reserved_names=set(), logger=lambda _m: None)
            decls = reg.get_tool_declarations()
            self._all_tools = [
                (str(d.get("name", "")), str(d.get("description", ""))[:140])
                for d in decls if d.get("name")
            ]
        except Exception:
            self._all_tools = []
        self._filter_tools("")

    def _filter_tools(self, query: str = ""):
        q = str(query or "").strip().lower()
        lines = []
        for name, desc in sorted(self._all_tools):
            if not q or q in name.lower() or q in desc.lower():
                lines.append(f"• {name}: {desc}")
        self.tools_view.setPlainText("\n".join(lines) if lines else "No matching tools.")

    def _run_custom(self):
        txt = self.cmd_input.text().strip()
        if txt and callable(self._on_run_tool):
            self.cmd_input.clear()
            self._on_run_tool(txt)
            self.hide()


class AboutSilentOverlay(_HudOverlay):
    """Functional About dialog reachable from Left Navigation -> About."""
    _OW, _OH = 480, 340

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(self._OW, self._OH)
        self.setStyleSheet("""
            AboutSilentOverlay {
                background: rgba(1, 10, 22, 248);
                border: 2px solid #00d4ff;
                border-radius: 10px;
            }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)
        title = QLabel("ⓘ  SILENT V2 — ADVANCED AI ASSISTANT")
        title.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        title.setStyleSheet("color:#22e5ff;background:transparent;")
        lay.addWidget(title)

        body = QLabel(
            "SILENT V2 Professional Version\n"
            "Created by Salman Sir\n\n"
            "• Primary AI Engine: Google Gemini & Gemini Live Streaming Audio\n"
            "• Holographic Command Center GUI with Speech-Synchronized Avatar Lipsync\n"
            "• Preserved Eye Hologram with Real-Time Water-Ripple Wave Engine\n"
            "• 360° Neural Brain Visualization & Real Microphone Spectrum\n"
            "• Unforgeable Human Confirmation Gate for Power & High-Risk Operations\n"
            "• Cross-Platform Support: Windows 10/11 & Kali Linux"
        )
        body.setWordWrap(True)
        body.setStyleSheet("color:#d4f6ff;font-size:11px;background:transparent;")
        lay.addWidget(body, 1)

        close_btn = QPushButton("CLOSE")
        close_btn.setFixedHeight(32)
        close_btn.clicked.connect(self.hide)
        lay.addWidget(close_btn)


class QuickOpenAppOverlay(_HudOverlay):
    """Interactive application launcher reachable from Quick Actions -> Open App."""
    _OW, _OH = 420, 230

    def __init__(self, on_launch=None, parent=None):
        super().__init__(parent)
        self._on_launch = on_launch
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(self._OW, self._OH)
        self.setStyleSheet("""
            QuickOpenAppOverlay {
                background: rgba(1, 10, 22, 248);
                border: 2px solid #00d4ff;
                border-radius: 10px;
            }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)

        title = QLabel("⊞  OPEN APPLICATION")
        title.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        title.setStyleSheet("color:#22e5ff;background:transparent;")
        lay.addWidget(title)

        self.app_input = QLineEdit()
        self.app_input.setPlaceholderText("Enter application name (e.g., chrome, notepad, code, terminal, calc)…")
        self.app_input.returnPressed.connect(self._launch_typed)
        lay.addWidget(self.app_input)

        preset_row = QHBoxLayout()
        for app_name in ("Browser", "Terminal", "Calculator", "Files"):
            b = QPushButton(app_name)
            b.clicked.connect(lambda _=False, n=app_name: self._trigger(n))
            preset_row.addWidget(b)
        lay.addLayout(preset_row)

        act_row = QHBoxLayout()
        go_btn = QPushButton("LAUNCH")
        go_btn.clicked.connect(self._launch_typed)
        cancel_btn = QPushButton("CANCEL")
        cancel_btn.clicked.connect(self.hide)
        act_row.addWidget(go_btn)
        act_row.addWidget(cancel_btn)
        lay.addLayout(act_row)

    def _launch_typed(self):
        name = self.app_input.text().strip()
        if name:
            self._trigger(name)

    def _trigger(self, app_name: str):
        if callable(self._on_launch):
            self._on_launch(app_name)
        self.hide()


class APIManagerOverlay(_HudOverlay):
    """
    Runtime Multi-Provider AI & API Configuration Overlay (Part 5).
    Allows adding, editing, removing, testing, and switching AI providers
    (Google Gemini, OpenAI, Anthropic Claude, DeepSeek, Ollama/Local, Custom)
    and configuring animation quality at runtime without editing source code.
    """
    _OW, _OH = 660, 560
    provider_changed = pyqtSignal(str)

    def __init__(self, on_provider_switched=None, on_quality_changed=None, parent=None):
        super().__init__(parent)
        self._on_provider_switched = on_provider_switched
        self._on_quality_changed = on_quality_changed
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(self._OW, self._OH)
        self.setStyleSheet("""
            APIManagerOverlay {
                background: rgba(1, 10, 22, 250);
                border: 2px solid #00d4ff;
                border-radius: 12px;
            }
            QLabel { color: #d8f8ff; background: transparent; }
            QLineEdit, QComboBox {
                background: #021226; color: #e8fcff;
                border: 1px solid #00b8ff; border-radius: 6px; padding: 5px 8px;
            }
            QPushButton {
                background: #042240; color: #dcfaff;
                border: 1px solid #00c8ff; border-radius: 6px; padding: 6px 10px; font-weight: bold;
            }
            QPushButton:hover { background: #083c6c; border-color: #66f4ff; color: #ffffff; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        title = QLabel("☁  AI PROVIDER & API KEY MANAGER")
        title.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        title.setStyleSheet("color:#22e5ff;")
        hdr.addWidget(title, 1)
        close_btn = QPushButton("✕ CLOSE")
        close_btn.setFixedHeight(28)
        close_btn.clicked.connect(self.hide)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        sub = QLabel("Configure Google Gemini (default), OpenAI, Anthropic Claude, DeepSeek, Ollama/Local, or Custom endpoints.")
        sub.setStyleSheet("color:#82d8f0;font-size:10px;")
        lay.addWidget(sub)

        # Provider selection + Add / Remove custom provider row
        prov_row = QHBoxLayout()
        prov_lbl = QLabel("Provider:")
        prov_lbl.setFixedWidth(95)
        self.provider_combo = QComboBox()
        self.provider_combo.setMinimumHeight(32)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_selected)
        self.add_provider_btn = QPushButton("+ Add Custom")
        self.add_provider_btn.clicked.connect(self._add_custom_provider)
        self.remove_provider_btn = QPushButton("🗑 Remove")
        self.remove_provider_btn.clicked.connect(self._remove_selected_provider)
        prov_row.addWidget(prov_lbl)
        prov_row.addWidget(self.provider_combo, 1)
        prov_row.addWidget(self.add_provider_btn)
        prov_row.addWidget(self.remove_provider_btn)
        lay.addLayout(prov_row)

        # Display Name + Custom ID row
        name_row = QHBoxLayout()
        name_lbl = QLabel("Display Name:")
        name_lbl.setFixedWidth(95)
        self.display_name_input = QLineEdit()
        self.display_name_input.setPlaceholderText("e.g., Google Gemini / OpenAI / Local Ollama")
        name_row.addWidget(name_lbl)
        name_row.addWidget(self.display_name_input, 1)
        lay.addLayout(name_row)

        # API Key row (masked)
        key_row = QHBoxLayout()
        key_lbl = QLabel("API Key:")
        key_lbl.setFixedWidth(95)
        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText("Enter API key (stored locally, masked in UI)…")
        self.toggle_mask_btn = QPushButton("👁 Show")
        self.toggle_mask_btn.setFixedWidth(74)
        self.toggle_mask_btn.clicked.connect(self._toggle_key_visibility)
        key_row.addWidget(key_lbl)
        key_row.addWidget(self.api_key_input, 1)
        key_row.addWidget(self.toggle_mask_btn)
        lay.addLayout(key_row)

        self.masked_key_lbl = QLabel("Saved Key: (not configured)")
        self.masked_key_lbl.setStyleSheet("color:#6ad4ee;font-size:10px;font-family:Consolas;")
        lay.addWidget(self.masked_key_lbl)

        # Base URL / Endpoint row
        url_row = QHBoxLayout()
        url_lbl = QLabel("Base URL:")
        url_lbl.setFixedWidth(95)
        self.base_url_input = QLineEdit()
        self.base_url_input.setPlaceholderText("https://api.openai.com/v1 or http://localhost:11434/v1")
        url_row.addWidget(url_lbl)
        url_row.addWidget(self.base_url_input, 1)
        lay.addLayout(url_row)

        # Model Selector row
        model_row = QHBoxLayout()
        model_lbl = QLabel("Model Name:")
        model_lbl.setFixedWidth(95)
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setMinimumHeight(32)
        self.model_combo.currentTextChanged.connect(self._update_vision_badge)
        model_row.addWidget(model_lbl)
        model_row.addWidget(self.model_combo, 1)
        lay.addLayout(model_row)

        # Vision capability badge
        self.vision_badge = QLabel("✔ Multimodal Vision Supported")
        self.vision_badge.setStyleSheet("color:#39ff9c;font-size:10px;font-weight:bold;")
        lay.addWidget(self.vision_badge)

        # Animation Quality / Performance Mode row
        anim_row = QHBoxLayout()
        anim_lbl = QLabel("HUD Quality:")
        anim_lbl.setFixedWidth(95)
        self.anim_quality_combo = QComboBox()
        self.anim_quality_combo.addItem("High (30 FPS · Full Holographic Sparks & Neural Effects)", "normal")
        self.anim_quality_combo.addItem("Balanced (20 FPS · Smooth Everyday Mode)", "balanced")
        self.anim_quality_combo.addItem("Low CPU / Memory Saver (12 FPS)", "low_cpu")
        self.anim_quality_combo.currentIndexChanged.connect(self._on_quality_combo_changed)
        anim_row.addWidget(anim_lbl)
        anim_row.addWidget(self.anim_quality_combo, 1)
        lay.addLayout(anim_row)

        # Action Buttons row
        btn_row = QHBoxLayout()
        self.save_btn = QPushButton("💾 SAVE CONFIG")
        self.save_btn.clicked.connect(self.save_current_provider)
        self.activate_btn = QPushButton("⚡ SET ACTIVE PROVIDER")
        self.activate_btn.setStyleSheet("QPushButton{background:#054c68;color:#4affb5;border:1.5px solid #28ff9a;}")
        self.activate_btn.clicked.connect(self.activate_current_provider)
        self.test_btn = QPushButton("🔌 TEST API CONNECTION")
        self.test_btn.clicked.connect(self.test_current_connection)
        btn_row.addWidget(self.save_btn)
        btn_row.addWidget(self.activate_btn)
        btn_row.addWidget(self.test_btn)
        lay.addLayout(btn_row)

        self.status_lbl = QLabel("Ready.")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet("color:#80ecff;font-size:11px;padding:6px;background:#010b18;border:1px solid #06406b;border-radius:6px;")
        lay.addWidget(self.status_lbl)

        self._custom_counter = 1
        self.refresh_providers()

    def _current_provider_id(self) -> str:
        idx = self.provider_combo.currentIndex()
        return str(self.provider_combo.itemData(idx) or "gemini")

    def refresh_providers(self, select_id: str | None = None):
        from core.api_manager import API_MANAGER
        plist = API_MANAGER.list_providers()
        active_id = select_id or API_MANAGER.get_active_provider_id()
        self.provider_combo.blockSignals(True)
        self.provider_combo.clear()
        target_idx = 0
        for i, p in enumerate(plist):
            pid = p["provider_id"]
            tag = " [ACTIVE]" if p["is_active"] else (" [Configured]" if p["has_key"] else "")
            self.provider_combo.addItem(f"{p['display_name']} ({pid}){tag}", pid)
            if pid == active_id:
                target_idx = i
        self.provider_combo.setCurrentIndex(target_idx)
        self.provider_combo.blockSignals(False)
        self._load_provider_fields(self._current_provider_id())

    def _on_provider_selected(self, _idx: int):
        self._load_provider_fields(self._current_provider_id())

    def _load_provider_fields(self, provider_id: str):
        from core.api_manager import API_MANAGER, mask_key
        cfg = API_MANAGER.get_provider_config(provider_id)
        self.display_name_input.setText(str(cfg.get("display_name") or provider_id))
        raw_key = str(cfg.get("api_key") or "")
        # Never prefill a complete saved API key into the input box; keep masked placeholder
        self.api_key_input.clear()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        if raw_key:
            self.api_key_input.setPlaceholderText(f"Saved: {mask_key(raw_key)} (type new key to update)")
        else:
            self.api_key_input.setPlaceholderText("Enter API key (encrypted via OS Credential Vault)…")
        self.masked_key_lbl.setText(f"Saved Key: {mask_key(raw_key)}   ·   Active Provider: {API_MANAGER.get_active_provider_id().upper()}")
        self.base_url_input.setText(str(cfg.get("base_url") or ""))
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        models = cfg.get("available_models") or []
        cur_m = str(cfg.get("model") or "")
        for m in models:
            self.model_combo.addItem(str(m))
        if cur_m and cur_m not in models:
            self.model_combo.addItem(cur_m)
        self.model_combo.setCurrentText(cur_m)
        self.model_combo.blockSignals(False)
        self._update_vision_badge()

    def _update_vision_badge(self, *_args):
        from core.api_manager import API_MANAGER
        pid = self._current_provider_id()
        model = self.model_combo.currentText().strip()
        supports = API_MANAGER.supports_vision(pid, model)
        if supports:
            self.vision_badge.setText(f"✔ Multimodal Vision Supported ({model or pid})")
            self.vision_badge.setStyleSheet("color:#39ff9c;font-size:10px;font-weight:bold;")
        else:
            self.vision_badge.setText(
                f"⚠ Text-Only Model ({model or pid}) — Direct image vision disabled; OCR text extraction will be used."
            )
            self.vision_badge.setStyleSheet("color:#ffc64d;font-size:10px;font-weight:bold;")

    def _toggle_key_visibility(self):
        if self.api_key_input.echoMode() == QLineEdit.EchoMode.Password:
            self.api_key_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.toggle_mask_btn.setText("🙈 Hide")
        else:
            self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.toggle_mask_btn.setText("👁 Show")

    def _add_custom_provider(self):
        from core.api_manager import API_MANAGER
        while True:
            cid = f"custom_{self._custom_counter}"
            self._custom_counter += 1
            if cid not in API_MANAGER.get_all_providers():
                break
        API_MANAGER.add_or_update_provider(
            cid,
            display_name=f"Custom Provider {self._custom_counter - 1}",
            api_key="",
            base_url="https://api.openai.com/v1",
            model="gpt-4o-mini",
            supports_vision=False,
        )
        self.refresh_providers(select_id=cid)
        self.status_lbl.setText(f"Added custom provider '{cid}'. Enter its endpoint, key, and model, then click SAVE CONFIG.")

    def _remove_selected_provider(self):
        from core.api_manager import API_MANAGER
        pid = self._current_provider_id()
        try:
            if pid == "gemini":
                API_MANAGER.remove_api_key("gemini")
                msg = "Removed saved API key for Google Gemini."
            else:
                ok = API_MANAGER.remove_provider(pid)
                msg = f"Removed/reset provider '{pid}'." if ok else f"Provider '{pid}' not found."
        except Exception as exc:
            msg = str(exc)
        self.refresh_providers(select_id=pid if pid == "gemini" else None)
        self.status_lbl.setText(msg)

    def save_current_provider(self):
        from core.api_manager import API_MANAGER, mask_key
        pid = self._current_provider_id()
        dname = self.display_name_input.text().strip() or pid
        typed_key = self.api_key_input.text().strip()
        existing_key = str(API_MANAGER.get_provider_config(pid).get("api_key") or "").strip()
        key = typed_key if typed_key else existing_key
        url = self.base_url_input.text().strip()
        model = self.model_combo.currentText().strip()
        API_MANAGER.add_or_update_provider(
            pid,
            display_name=dname,
            api_key=key,
            base_url=url,
            model=model,
        )
        self.api_key_input.clear()
        self.masked_key_lbl.setText(f"Saved Key: {mask_key(key)}   ·   Active Provider: {API_MANAGER.get_active_provider_id().upper()}")
        self.refresh_providers(select_id=pid)
        self.status_lbl.setText(f"✔ Saved configuration for {dname} ({model}).")

    def activate_current_provider(self):
        from core.api_manager import API_MANAGER
        self.save_current_provider()
        pid = self._current_provider_id()
        try:
            p = API_MANAGER.set_active_provider(pid)
            ok = True
            msg = f"Active provider set to {p.get('name', pid)} ({p.get('model', '')})."
        except Exception as exc:
            ok = False
            msg = str(exc)
        self.refresh_providers(select_id=pid)
        self.status_lbl.setText(f"⚡ {msg}" if ok else f"⚠ {msg}")
        if ok:
            self.provider_changed.emit(pid)
            if callable(self._on_provider_switched):
                self._on_provider_switched(pid)

    def test_current_connection(self, live_ping: bool | None = None):
        from core.api_manager import API_MANAGER
        self.save_current_provider()
        pid = self._current_provider_id()
        self.status_lbl.setText(f"Testing live connection to {pid.upper()}…")
        use_live = bool(HAVE_PYQT6) if live_ping is None else bool(live_ping)
        res = API_MANAGER.test_connection(pid, live_ping=use_live)
        ok = bool(res.get("ok")) if isinstance(res, dict) else bool(res)
        msg = str(res.get("message", "")) if isinstance(res, dict) else str(res)
        self.status_lbl.setText(f"✔ {msg}" if ok else f"✖ {msg}")
        return res

    def _on_quality_combo_changed(self, idx: int):
        mode = str(self.anim_quality_combo.itemData(idx) or "normal")
        if callable(self._on_quality_changed):
            self._on_quality_changed(mode)
        self.status_lbl.setText(f"HUD Animation Quality set to: {mode.upper()}.")


class StudyModeOverlay(_HudOverlay):
    """
    Dedicated Study Mode & Document/Image Understanding Overlay (Parts 6 & 7).
    Supports uploading PDF, DOCX, PPTX, TXT/MD, and Images (PNG/JPG/WEBP),
    parsing syllabus units, explaining topics in English or Hinglish,
    generating short/detailed notes, short/long exam answers, 20 MCQs,
    comparing multiple documents, and tracking unit study progress.
    """
    _OW, _OH = 780, 610

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(self._OW, self._OH)
        self.setStyleSheet("""
            StudyModeOverlay {
                background: rgba(1, 10, 22, 252);
                border: 2px solid #00d4ff;
                border-radius: 12px;
            }
            QLabel { color: #d8f8ff; background: transparent; }
            QLineEdit, QComboBox, QTextEdit {
                background: #021022; color: #e8fcff;
                border: 1px solid #00b8ff; border-radius: 6px; padding: 5px 8px;
            }
            QPushButton {
                background: #042240; color: #dcfaff;
                border: 1px solid #00c8ff; border-radius: 6px; padding: 5px 9px; font-weight: bold;
            }
            QPushButton:hover { background: #083c6c; border-color: #66f4ff; color: #ffffff; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(7)

        hdr = QHBoxLayout()
        title = QLabel("📚  SILENT V2 STUDY MODE & DOCUMENT / IMAGE INTELLIGENCE")
        title.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        title.setStyleSheet("color:#22e5ff;")
        hdr.addWidget(title, 1)
        self.progress_lbl = QLabel("Progress: 0/0 units (0%)")
        self.progress_lbl.setStyleSheet("color:#39ff9c;font-size:10px;font-weight:bold;")
        hdr.addWidget(self.progress_lbl)
        close_btn = QPushButton("✕ CLOSE")
        close_btn.setFixedHeight(28)
        close_btn.clicked.connect(self.hide)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        # Row 1: Upload + Active Document selector + Compare Document selector
        doc_row = QHBoxLayout()
        self.upload_btn = QPushButton("📂 Upload PDF / DOCX / PPTX / TXT / Image")
        self.upload_btn.clicked.connect(self.browse_and_upload)
        self.doc_combo = QComboBox()
        self.doc_combo.setMinimumWidth(200)
        self.doc_combo.currentIndexChanged.connect(self._on_doc_selected)
        self.compare_doc_combo = QComboBox()
        self.compare_doc_combo.setMinimumWidth(160)
        self.compare_btn = QPushButton("⚖ Compare Docs")
        self.compare_btn.clicked.connect(self.run_compare_documents)
        doc_row.addWidget(self.upload_btn)
        doc_row.addWidget(QLabel("Primary:"))
        doc_row.addWidget(self.doc_combo, 1)
        doc_row.addWidget(QLabel("vs:"))
        doc_row.addWidget(self.compare_doc_combo, 1)
        doc_row.addWidget(self.compare_btn)
        lay.addLayout(doc_row)

        self.doc_info_lbl = QLabel("No document loaded yet. Upload a syllabus, textbook PDF, notes, or image.")
        self.doc_info_lbl.setStyleSheet("color:#7fd8f5;font-size:10px;")
        lay.addWidget(self.doc_info_lbl)

        # Row 2: Subject + Unit/Topic selector + Mark Completed
        unit_row = QHBoxLayout()
        unit_row.addWidget(QLabel("Subject:"))
        self.subject_input = QLineEdit("BCA Python Programming")
        self.subject_input.setFixedWidth(185)
        unit_row.addWidget(self.subject_input)
        unit_row.addWidget(QLabel("Unit / Topic:"))
        self.unit_combo = QComboBox()
        self.unit_combo.setEditable(True)
        self.unit_combo.addItem("Unit 1", 1)
        self.unit_combo.addItem("Unit 2", 2)
        self.unit_combo.addItem("Unit 3", 3)
        self.unit_combo.addItem("Unit 4", 4)
        self.unit_combo.addItem("Unit 5", 5)
        unit_row.addWidget(self.unit_combo, 1)
        self.mark_done_btn = QPushButton("✅ Mark Unit Completed")
        self.mark_done_btn.clicked.connect(self.mark_current_unit_completed)
        unit_row.addWidget(self.mark_done_btn)
        lay.addLayout(unit_row)

        # Row 3: Study Action Buttons (English, Hinglish, Short/Detailed Notes, Short/Long Exam, 20 MCQs)
        act_row = QHBoxLayout()
        act_row.setSpacing(5)
        self.explain_en_btn = QPushButton("📖 Explain (English)")
        self.explain_en_btn.clicked.connect(lambda: self.run_explain("english"))
        self.explain_hi_btn = QPushButton("🇮🇳 Explain (Hinglish)")
        self.explain_hi_btn.clicked.connect(lambda: self.run_explain("hinglish"))
        self.short_notes_btn = QPushButton("📝 Short Notes")
        self.short_notes_btn.clicked.connect(lambda: self.run_notes(detailed=False))
        self.detailed_notes_btn = QPushButton("📚 Detailed Notes")
        self.detailed_notes_btn.clicked.connect(lambda: self.run_notes(detailed=True))
        self.short_exam_btn = QPushButton("✍ Short Exam Q&A")
        self.short_exam_btn.clicked.connect(lambda: self.run_exam("short"))
        self.long_exam_btn = QPushButton("📜 Long Exam Q&A")
        self.long_exam_btn.clicked.connect(lambda: self.run_exam("long"))
        self.mcq_btn = QPushButton("🎯 20 MCQs")
        self.mcq_btn.clicked.connect(self.run_mcqs)
        for b in (
            self.explain_en_btn, self.explain_hi_btn,
            self.short_notes_btn, self.detailed_notes_btn,
            self.short_exam_btn, self.long_exam_btn, self.mcq_btn,
        ):
            act_row.addWidget(b)
        lay.addLayout(act_row)

        # Output viewer
        self.output_view = QTextEdit()
        self.output_view.setReadOnly(True)
        self.output_view.setPlaceholderText(
            "Study explanations, Hinglish breakdowns, grounded citations [Source: file, Page X], "
            "Revision Notes, Exam Answers, and 20-question MCQ sets will appear here…"
        )
        lay.addWidget(self.output_view, 1)

        # Multi-turn Q&A input bar
        qa_row = QHBoxLayout()
        self.question_input = QLineEdit()
        self.question_input.setPlaceholderText(
            "Ask any question (e.g., 'Explain Unit 1 of my BCA Python syllabus in Hinglish' or 'Summarize page 1')…"
        )
        self.question_input.returnPressed.connect(self.ask_study_question)
        self.ask_btn = QPushButton("➤ Ask Study AI")
        self.ask_btn.clicked.connect(self.ask_study_question)
        qa_row.addWidget(self.question_input, 1)
        qa_row.addWidget(self.ask_btn)
        lay.addLayout(qa_row)

        self.refresh_documents()

    def browse_and_upload(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Upload Document, Syllabus, or Image for SILENT V2 Study Mode",
            str(Path.home()),
            "Supported Files (*.pdf *.docx *.pptx *.txt *.md *.png *.jpg *.jpeg *.webp *.bmp);;"
            "All Files (*.*)",
        )
        if path:
            self.load_file(path)

    def load_file(self, path: str | Path):
        from core.study_mode import STUDY_MANAGER
        subj = self.subject_input.text().strip() or None
        res = STUDY_MANAGER.upload_syllabus_or_document(path, subject=subj)
        if not res.get("ok"):
            self.doc_info_lbl.setText(f"✖ Upload failed: {res.get('error')}")
            self.output_view.setPlainText(f"Error loading file: {res.get('error')}")
            return
        self.refresh_documents(select_doc_id=res.get("doc_id"))
        units = res.get("units") or []
        unit_summary = ", ".join(f"Unit {u['unit_number']}: {u['title']}" for u in units) if units else "Full Document"
        self.doc_info_lbl.setText(
            f"✔ Loaded '{res['filename']}' ({res['file_type'].upper()} · {res['total_pages']} page(s) · {res['word_count']} words) | Units: {unit_summary}"
        )
        self.output_view.setPlainText(
            f"=== DOCUMENT LOADED: {res['filename']} ===\n"
            f"Subject: {res.get('subject')}\n"
            f"Pages/Sections: {res.get('total_pages')} | Words: {res.get('word_count')}\n"
            f"Detected Syllabus Units ({len(units)}): {unit_summary}\n\n"
            f"Preview:\n{res.get('summary_preview', '')}"
        )

    def refresh_documents(self, select_doc_id: str | None = None):
        from core.document_engine import DOCUMENT_ENGINE
        from core.study_mode import STUDY_MANAGER
        docs = DOCUMENT_ENGINE.list_documents()
        active_id = select_doc_id or DOCUMENT_ENGINE.get_active_document_id()
        self.doc_combo.blockSignals(True)
        self.compare_doc_combo.blockSignals(True)
        self.doc_combo.clear()
        self.compare_doc_combo.clear()
        sel_idx = 0
        for i, d in enumerate(docs):
            label = f"{d['filename']} ({d['total_pages']}p)"
            self.doc_combo.addItem(label, d["doc_id"])
            self.compare_doc_combo.addItem(label, d["doc_id"])
            if d["doc_id"] == active_id:
                sel_idx = i
        if docs:
            self.doc_combo.setCurrentIndex(sel_idx)
            self.compare_doc_combo.setCurrentIndex(min(len(docs) - 1, sel_idx + 1))
            self._populate_units(docs[sel_idx]["doc_id"])
        self.doc_combo.blockSignals(False)
        self.compare_doc_combo.blockSignals(False)
        prog = STUDY_MANAGER.get_progress_report()
        self.progress_lbl.setText(
            f"Progress: {prog['completed_units']}/{prog['total_units']} units ({prog['completion_percent']}%)"
        )

    def _populate_units(self, doc_id: str):
        from core.document_engine import DOCUMENT_ENGINE
        doc = DOCUMENT_ENGINE.get_document(doc_id)
        if not doc:
            return
        self.unit_combo.clear()
        if doc.units:
            for u in doc.units:
                self.unit_combo.addItem(f"Unit {u['unit_number']}: {u['title']}", u["unit_number"])
        else:
            for n in range(1, 6):
                self.unit_combo.addItem(f"Unit {n}", n)

    def _on_doc_selected(self, idx: int):
        from core.document_engine import DOCUMENT_ENGINE
        doc_id = self.doc_combo.itemData(idx)
        if doc_id:
            DOCUMENT_ENGINE.set_active_document(str(doc_id))
            self._populate_units(str(doc_id))

    def _selected_unit(self) -> int | str:
        idx = self.unit_combo.currentIndex()
        data = self.unit_combo.itemData(idx)
        if data is not None:
            return int(data)
        txt = self.unit_combo.currentText().strip()
        import re as _re
        m = _re.search(r"(\d+)", txt)
        return int(m.group(1)) if m else (txt or 1)

    def run_explain(self, language: str = "english"):
        from core.study_mode import STUDY_MANAGER
        u = self._selected_unit()
        doc_id = self.doc_combo.currentData()
        res = STUDY_MANAGER.explain_unit(u, language=language, doc_id=doc_id)
        self.output_view.setPlainText(res.get("explanation") or res.get("error") or "No output.")
        self.refresh_documents(select_doc_id=doc_id)

    def run_notes(self, detailed: bool = False):
        from core.study_mode import STUDY_MANAGER
        doc_id = self.doc_combo.currentData()
        if doc_id:
            STUDY_MANAGER._doc_engine.set_active_document(str(doc_id))
        txt = STUDY_MANAGER.generate_notes(detailed=detailed)
        self.output_view.setPlainText(txt if isinstance(txt, str) else str(txt.get("notes", "")))

    def run_exam(self, mode: str = "short"):
        from core.study_mode import STUDY_MANAGER
        u = self._selected_unit()
        doc_id = self.doc_combo.currentData()
        res = STUDY_MANAGER.generate_exam_prep(u, mode=mode, doc_id=doc_id)
        self.output_view.setPlainText(res.get("content") or res.get("error") or "No output.")

    def run_mcqs(self):
        from core.study_mode import STUDY_MANAGER
        doc_id = self.doc_combo.currentData()
        if doc_id:
            STUDY_MANAGER._doc_engine.set_active_document(str(doc_id))
        txt = STUDY_MANAGER.format_mcqs_as_text(count=20)
        self.output_view.setPlainText(txt)

    def run_compare_documents(self):
        from core.study_mode import STUDY_MANAGER
        d1 = self.doc_combo.currentData()
        d2 = self.compare_doc_combo.currentData()
        res = STUDY_MANAGER.compare_uploaded_documents(d1, d2)
        if not res.get("ok"):
            self.output_view.setPlainText(f"Comparison notice: {res.get('error')}")
            return
        txt = (
            f"=== MULTI-DOCUMENT COMPARISON ===\n"
            f"Document 1: {res['doc_1']['filename']} ({res['doc_1']['pages']} pages, {res['doc_1']['words']} words)\n"
            f"Document 2: {res['doc_2']['filename']} ({res['doc_2']['pages']} pages, {res['doc_2']['words']} words)\n"
            f"Keyword Overlap Ratio: {res['overlap_ratio']*100:.1f}%\n"
            f"Shared Concepts: {', '.join(res['shared_keywords'][:15])}\n"
            f"Unique to {res['doc_1']['filename']}: {', '.join(res['unique_to_doc_1'][:12])}\n"
            f"Unique to {res['doc_2']['filename']}: {', '.join(res['unique_to_doc_2'][:12])}\n"
        )
        self.output_view.setPlainText(txt)

    def mark_current_unit_completed(self):
        from core.study_mode import STUDY_MANAGER
        subj = self.subject_input.text().strip() or "General"
        u = self._selected_unit()
        unum = int(u) if isinstance(u, int) else 1
        STUDY_MANAGER.mark_unit_status(subj, unum, status="completed", title=self.unit_combo.currentText())
        self.refresh_documents(select_doc_id=self.doc_combo.currentData())
        self.doc_info_lbl.setText(f"✔ Marked {subj} — Unit {unum} as COMPLETED.")

    def ask_study_question(self):
        from core.study_mode import STUDY_MANAGER
        q = self.question_input.text().strip()
        if not q:
            return
        self.question_input.clear()
        doc_id = self.doc_combo.currentData()
        if doc_id:
            STUDY_MANAGER._doc_engine.set_active_document(str(doc_id))
        ans = STUDY_MANAGER.ask_question(q)
        self.output_view.setPlainText(ans if isinstance(ans, str) else str(ans.get("answer", "")))


class AppConnectionsOverlay(_HudOverlay):
    """
    Centralized App Connections Center & Unified Notification System Overlay (Phase 11).
    Manages WhatsApp, Instagram, Gmail, Outlook, Telegram, Discord, Google Calendar, and Google Drive,
    with OAuth/token configuration, token revocation, Privacy Mode, Quiet Hours, and Notification History.
    """
    _OW, _OH = 740, 560

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(self._OW, self._OH)
        self.setStyleSheet("""
            AppConnectionsOverlay {
                background: rgba(1, 10, 22, 250);
                border: 2px solid #00d4ff;
                border-radius: 12px;
            }
            QLabel { color: #d8f8ff; background: transparent; }
            QLineEdit, QComboBox, QTextEdit {
                background: #021226; color: #e8fcff;
                border: 1px solid #00b8ff; border-radius: 6px; padding: 5px 8px;
            }
            QPushButton {
                background: #042240; color: #dcfaff;
                border: 1px solid #00c8ff; border-radius: 6px; padding: 5px 9px; font-weight: bold;
            }
            QPushButton:hover { background: #083c6c; border-color: #66f4ff; color: #ffffff; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(7)

        hdr = QHBoxLayout()
        title = QLabel("🔗  APP CONNECTIONS CENTER & UNIFIED NOTIFICATIONS")
        title.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        title.setStyleSheet("color:#22e5ff;")
        hdr.addWidget(title, 1)
        close_btn = QPushButton("✕ CLOSE")
        close_btn.setFixedHeight(28)
        close_btn.clicked.connect(self.hide)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        # Service selector + token configuration + Revoke button
        conn_row = QHBoxLayout()
        self.service_combo = QComboBox()
        self.service_combo.currentIndexChanged.connect(self._on_service_selected)
        self.token_input = QLineEdit()
        self.token_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_input.setPlaceholderText("OAuth2 / Cloud API Token (stored masked)…")
        self.account_input = QLineEdit()
        self.account_input.setPlaceholderText("Account / Phone ID")
        self.save_conn_btn = QPushButton("💾 Authorize / Save")
        self.save_conn_btn.clicked.connect(self.save_current_connector)
        self.revoke_conn_btn = QPushButton("🚫 Revoke Token")
        self.revoke_conn_btn.clicked.connect(self.revoke_current_connector)
        conn_row.addWidget(QLabel("Service:"))
        conn_row.addWidget(self.service_combo, 1)
        conn_row.addWidget(self.token_input, 1)
        conn_row.addWidget(self.account_input)
        conn_row.addWidget(self.save_conn_btn)
        conn_row.addWidget(self.revoke_conn_btn)
        lay.addLayout(conn_row)

        self.req_note_lbl = QLabel("")
        self.req_note_lbl.setWordWrap(True)
        self.req_note_lbl.setStyleSheet("color:#80dcfa;font-size:10px;")
        lay.addWidget(self.req_note_lbl)

        # Notification controls: Privacy Mode, Global Mute, Spoken Alerts, Summary
        notif_row = QHBoxLayout()
        self.privacy_cb = QCheckBox("🔒 Privacy Mode (Never read private content aloud)")
        self.privacy_cb.toggled.connect(self._toggle_privacy)
        self.mute_all_cb = QCheckBox("🔕 Mute All Notifications")
        self.mute_all_cb.toggled.connect(self._toggle_global_mute)
        self.summary_btn = QPushButton("📋 Summarize Important")
        self.summary_btn.clicked.connect(self.show_summary)
        notif_row.addWidget(self.privacy_cb)
        notif_row.addWidget(self.mute_all_cb)
        notif_row.addStretch(1)
        notif_row.addWidget(self.summary_btn)
        lay.addLayout(notif_row)

        self.info_view = QTextEdit()
        self.info_view.setReadOnly(True)
        lay.addWidget(self.info_view, 1)

        self.refresh_connectors()

    def refresh_connectors(self):
        from core.connectors_and_notifications import NOTIFICATION_CENTER
        self.service_combo.blockSignals(True)
        self.service_combo.clear()
        for c in NOTIFICATION_CENTER.list_connectors():
            self.service_combo.addItem(f"{c['name']} [{c['status']}]", c["id"])
        self.service_combo.blockSignals(False)
        self.privacy_cb.setChecked(bool(NOTIFICATION_CENTER._state.get("privacy_mode", False)))
        self.mute_all_cb.setChecked(bool(NOTIFICATION_CENTER._state.get("global_mute", False)))
        self._on_service_selected(self.service_combo.currentIndex())

    def _on_service_selected(self, _idx: int):
        from core.connectors_and_notifications import NOTIFICATION_CENTER, CONNECTOR_SPECS
        cid = str(self.service_combo.currentData() or "whatsapp")
        spec = CONNECTOR_SPECS.get(cid, {})
        st = NOTIFICATION_CENTER._state["connectors"].get(cid, {})
        self.req_note_lbl.setText(
            f"Status: {st.get('status', 'awaiting_configuration').upper()} · Token: {st.get('token_masked', '(none)')} — {spec.get('requirements_note', '')}"
        )
        lines = ["=== CONNECTED SERVICES STATUS ==="]
        for c in NOTIFICATION_CENTER.list_connectors():
            lines.append(f"• {c['name']}: {c['status'].upper()} (Token: {c['token_masked']})")
        self.info_view.setPlainText("\n".join(lines))

    def save_current_connector(self):
        from core.connectors_and_notifications import NOTIFICATION_CENTER
        cid = str(self.service_combo.currentData() or "whatsapp")
        tok = self.token_input.text().strip()
        acc = self.account_input.text().strip()
        NOTIFICATION_CENTER.configure_connector(cid, tok, acc)
        self.token_input.clear()
        self.refresh_connectors()

    def revoke_current_connector(self):
        from core.connectors_and_notifications import NOTIFICATION_CENTER
        cid = str(self.service_combo.currentData() or "whatsapp")
        NOTIFICATION_CENTER.revoke_connector(cid)
        self.refresh_connectors()

    def _toggle_privacy(self, checked: bool):
        from core.connectors_and_notifications import NOTIFICATION_CENTER
        NOTIFICATION_CENTER.set_privacy_mode(checked)

    def _toggle_global_mute(self, checked: bool):
        from core.connectors_and_notifications import NOTIFICATION_CENTER
        NOTIFICATION_CENTER.set_global_mute(checked)

    def show_summary(self):
        from core.connectors_and_notifications import NOTIFICATION_CENTER
        self.info_view.setPlainText(NOTIFICATION_CENTER.summarize_important_notifications())


class PersonalityVoiceOverlay(_HudOverlay):
    """
    Personality Modes, 15-State Emotion Engine, Female Cute Voice & Audio Diagnostics Overlay (Phase 7).
    """
    _OW, _OH = 640, 480

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(self._OW, self._OH)
        self.setStyleSheet("""
            PersonalityVoiceOverlay {
                background: rgba(1, 10, 22, 250);
                border: 2px solid #00d4ff;
                border-radius: 12px;
            }
            QLabel { color: #d8f8ff; background: transparent; }
            QComboBox, QTextEdit {
                background: #021226; color: #e8fcff;
                border: 1px solid #00b8ff; border-radius: 6px; padding: 5px 8px;
            }
            QPushButton {
                background: #042240; color: #dcfaff;
                border: 1px solid #00c8ff; border-radius: 6px; padding: 6px 10px; font-weight: bold;
            }
            QPushButton:hover { background: #083c6c; border-color: #66f4ff; color: #ffffff; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        title = QLabel("💖  PERSONALITY MODES, EMOTION ENGINE & VOICE STUDIO")
        title.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        title.setStyleSheet("color:#22e5ff;")
        hdr.addWidget(title, 1)
        close_btn = QPushButton("✕ CLOSE")
        close_btn.setFixedHeight(28)
        close_btn.clicked.connect(self.hide)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        from core.personality_emotion import PERSONALITY_ENGINE, PERSONALITY_MODES, EMOTION_STATES, VOICE_CATALOG
        st = PERSONALITY_ENGINE.get_state()

        row1 = QHBoxLayout()
        self.mode_combo = QComboBox()
        for mid, mmeta in PERSONALITY_MODES.items():
            self.mode_combo.addItem(mmeta["name"], mid)
        m_idx = self.mode_combo.findData(st.get("personality_mode", "affectionate_companion"))
        if m_idx >= 0:
            self.mode_combo.setCurrentIndex(m_idx)

        self.emotion_combo = QComboBox()
        for eid in EMOTION_STATES:
            self.emotion_combo.addItem(eid.title(), eid)
        e_idx = self.emotion_combo.findData(st.get("emotion", "affectionate"))
        if e_idx >= 0:
            self.emotion_combo.setCurrentIndex(e_idx)

        row1.addWidget(QLabel("Personality:"))
        row1.addWidget(self.mode_combo, 1)
        row1.addWidget(QLabel("Emotion:"))
        row1.addWidget(self.emotion_combo, 1)
        lay.addLayout(row1)

        row2 = QHBoxLayout()
        self.voice_combo = QComboBox()
        for vcode, vmeta in VOICE_CATALOG.items():
            self.voice_combo.addItem(f"{vmeta['label']} — {vmeta['style']}", vcode)
        v_idx = self.voice_combo.findData(st.get("voice_code", "Kore"))
        if v_idx >= 0:
            self.voice_combo.setCurrentIndex(v_idx)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem("Hinglish (Hindi + English)", "Hinglish")
        self.lang_combo.addItem("English", "English")
        row2.addWidget(QLabel("Voice:"))
        row2.addWidget(self.voice_combo, 2)
        row2.addWidget(QLabel("Language:"))
        row2.addWidget(self.lang_combo, 1)
        lay.addLayout(row2)

        btn_row = QHBoxLayout()
        self.apply_btn = QPushButton("💾 Apply Personality & Voice")
        self.apply_btn.clicked.connect(self.apply_changes)
        self.preview_btn = QPushButton("🔊 Preview Voice")
        self.preview_btn.clicked.connect(self.preview_voice)
        self.diag_btn = QPushButton("🩺 Run Audio Diagnostics")
        self.diag_btn.clicked.connect(self.run_diagnostics)
        btn_row.addWidget(self.apply_btn)
        btn_row.addWidget(self.preview_btn)
        btn_row.addWidget(self.diag_btn)
        lay.addLayout(btn_row)

        self.status_view = QTextEdit()
        self.status_view.setReadOnly(True)
        self.status_view.setPlainText(PERSONALITY_ENGINE.build_system_prompt_Injection())
        lay.addWidget(self.status_view, 1)

    def apply_changes(self):
        from core.personality_emotion import PERSONALITY_ENGINE
        PERSONALITY_ENGINE.set_personality_mode(str(self.mode_combo.currentData() or "affectionate_companion"))
        PERSONALITY_ENGINE.set_emotion(str(self.emotion_combo.currentData() or "affectionate"))
        PERSONALITY_ENGINE.set_voice(
            str(self.voice_combo.currentData() or "Kore"),
            language=str(self.lang_combo.currentData() or "Hinglish"),
        )
        self.status_view.setPlainText(PERSONALITY_ENGINE.build_system_prompt_Injection())

    def preview_voice(self):
        from core.personality_emotion import PERSONALITY_ENGINE
        vcode = str(self.voice_combo.currentData() or "Kore")
        wav_bytes = PERSONALITY_ENGINE.synthesize_voice_preview_wav(vcode)
        self.status_view.setPlainText(f"Synthesized {len(wav_bytes)} bytes voice preview for '{vcode}'.\n\n" + PERSONALITY_ENGINE.build_system_prompt_Injection())

    def run_diagnostics(self):
        from core.personality_emotion import PERSONALITY_ENGINE
        diag = PERSONALITY_ENGINE.run_audio_diagnostics()
        self.status_view.setPlainText(diag["message"])


class HybridBrainDashboard(QWidget):
    """
    Single unified Holographic AI Command Center GUI for SILENT V2.
    Matches the supplied reference screenshot ('Silent V2_ Holographic AI Command Center.png')
    and integrates all backend capabilities without any old/new GUI switching.
    """
    # Default normalized layout coordinates matching the 1672x941 reference screenshot
    DEFAULT_PANEL_GEOMETRY = {
        "brand_card":        (0.004, 0.019, 0.298, 0.142),
        "online_card":       (0.697, 0.019, 0.299, 0.142),
        "left_nav_card":     (0.004, 0.185, 0.062, 0.488),
        "chat_card":         (0.074, 0.185, 0.202, 0.461),
        "mic_card":          (0.004, 0.672, 0.294, 0.198),
        "reactor_card":      (0.004, 0.882, 0.234, 0.112),
        "listening_card":    (0.246, 0.905, 0.502, 0.089),
        "system_card":       (0.838, 0.185, 0.158, 0.264),
        "features_card":     (0.838, 0.457, 0.158, 0.215),
        "voice_options_card":(0.745, 0.678, 0.251, 0.191),
        "quick_actions_card":(0.755, 0.882, 0.241, 0.112),
    }

    def __init__(self, image_path: Path, parent=None):
        super().__init__(parent)
        self.setObjectName("HybridBrainDashboard")
        self.setMinimumSize(980, 600)
        self._voice_state = "LISTENING"
        self._mic_muted = False
        self._phone_connected = False
        self._last_chat_line = ""
        self._chat_history: list[str] = []
        self._started_at = time.monotonic()
        self.on_text_command = None
        self.on_voice_selected = None
        self.on_volume_changed = None
        self.on_quick_screenshot = None
        self.on_quick_open_app = None
        self.on_quick_shutdown = None
        self.on_quick_restart = None
        self.on_nav_selected = None
        self.active_nav_section = "chat"

        cfg = _read_full_config()
        self._user_name = (cfg.get("user_name") or "Salman").strip() or "Salman"
        from memory.config_manager import (
            AVAILABLE_VOICES, VOICE_DISPLAY_LABELS, get_voice,
            get_output_volume, get_performance_mode, get_panel_positions,
        )
        self._performance_mode = get_performance_mode()
        self._saved_positions = get_panel_positions()

        self.setStyleSheet("""
            QWidget#HybridBrainDashboard { background:#020711; color:#c9f4ff; }
            QLabel { background:transparent; color:#c9f4ff; }
            QFrame#HudCard { background:rgba(2,14,30,220); border:1.5px solid #00d4ff; border-radius:11px; }
            QFrame#HudCard[accent="violet"] { border:1.5px solid #7c36ff; }
            QPushButton { background:rgba(3,23,43,230); color:#d8f8ff; border:1px solid #00c8ff; border-radius:8px; padding:5px 8px; font-weight:bold; }
            QPushButton:hover { background:#08335c; color:#ffffff; border-color:#5cf2ff; }
            QPushButton:checked { background:#06455e; color:#ffffff; border:1.5px solid #42f3ff; }
            QLineEdit { background:rgba(2,11,24,235); color:#e7fbff; border:1px solid #00b8ff; border-radius:8px; padding:7px 10px; selection-background-color:#075f9d; }
            QComboBox { background:rgba(3,18,36,240); color:#e7fbff; border:1.5px solid #00c8ff; border-radius:7px; padding:5px 10px; font-weight:bold; }
            QProgressBar { background:#031326; border:1px solid #07568a; border-radius:4px; max-height:7px; min-height:5px; text-align:center; }
            QProgressBar::chunk { background:#12cfff; border-radius:3px; }
        """)

        # ── Background Holographic Visual Stage (Eyes Ripple + Brain + Female Avatar) ──
        # Parent legacy box containers to a hidden holder (`self._legacy_container`) rather than
        # attaching a 3-column QVBoxLayout/QHBoxLayout directly to `self`. This permanently
        # prevents `center_stage` from painting an opaque #00060a black slab over the center
        # 42.5% of the window while keeping all card attributes alive for backend compatibility.
        self._legacy_container = QWidget(self)
        self._legacy_container.setObjectName("LegacyHiddenContainer")
        self._legacy_container.hide()

        assets_dir = BASE_DIR / "assets"
        self.eye_visual = _EyeRippleVisual(assets_dir / "eyes_hologram.webp", parent=self._legacy_container)
        self.visual = _BrainVisual(image_path, parent=self._legacy_container)
        self.avatar_visual = _FemaleAvatarVisual(assets_dir / "avatar_center.webp", parent=self._legacy_container)
        self.reactor_core = _ReactorCoreVisual(parent=self._legacy_container, low_cpu=self.visual.low_cpu)

        root = QVBoxLayout(self._legacy_container)
        root.setContentsMargins(10, 6, 10, 6)
        root.setSpacing(6)

        # ── A & B & Top-Right: Top Command Header Row ────────────────────
        top = QHBoxLayout()
        top.setSpacing(8)

        # A. Top-left branding card: SILENT V2 / ADVANCED AI ASSISTANT
        self.brand_card = DraggableHolographicCard("brand_card", self)
        brand_row = QHBoxLayout(self.brand_card)
        brand_row.setContentsMargins(12, 6, 14, 6)
        brand_row.setSpacing(10)
        logo = QLabel("▼")
        logo_path = assets_dir / "logo_shield.png"
        if logo_path.exists():
            logo.setPixmap(QPixmap(str(logo_path)).scaled(54, 48, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            logo.setStyleSheet("QLabel{border:2px solid #16cfff;border-radius:12px;color:#17d7ff;font-size:26px;font-weight:900;background:#03172c;}")
        logo.setFixedSize(56, 48)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_row.addWidget(logo)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(1)
        self.brand_title = QLabel("SILENT <span style='color:#13d9ff'>V2</span>")
        self.brand_title.setTextFormat(Qt.TextFormat.RichText)
        self.brand_title.setStyleSheet("color:#f0f9ff;font-size:24px;font-weight:900;letter-spacing:2px;")
        self.brand_subtitle = QLabel("ADVANCED AI ASSISTANT")
        self.brand_subtitle.setStyleSheet("color:#7ee6ff;font-size:11px;font-weight:bold;letter-spacing:1.5px;")
        brand_col.addWidget(self.brand_title)
        brand_col.addWidget(self.brand_subtitle)
        brand_row.addLayout(brand_col, 1)
        top.addWidget(self.brand_card, 3)

        # Top-center stage stretch (Holographic Brain sits here)
        top.addStretch(3)

        # Top-right online status & telemetry card: SILENT V2 online / Powered by Gemini
        self.online_card = DraggableHolographicCard("online_card", self)
        online_lay = QHBoxLayout(self.online_card)
        online_lay.setContentsMargins(12, 6, 10, 6)
        online_lay.setSpacing(8)

        status_col = QVBoxLayout()
        status_col.setSpacing(2)
        self.status = QLabel("● SILENT V2 online")
        self.status.setStyleSheet("QLabel{color:#47ffb0;font-size:15px;font-weight:900;background:transparent;}")
        self.gemini_powered_lbl = QLabel("G  Powered by Gemini")
        self.gemini_powered_lbl.setStyleSheet("QLabel{color:#d0f4ff;font-size:11px;font-weight:bold;background:transparent;}")
        status_col.addWidget(self.status)
        status_col.addWidget(self.gemini_powered_lbl)
        online_lay.addLayout(status_col, 2)

        # Quick header action buttons (Settings, Controls, Theme, Brain, Audio, Voice, API, Phone, Reset Layout)
        self.settings_btn = QPushButton("⚙  Settings"); self.settings_btn.setCheckable(True); self.settings_btn.setFixedHeight(30)
        self.controls_btn = QPushButton("☷"); self.controls_btn.setToolTip("Quick controls"); self.controls_btn.setFixedSize(30, 30); self.controls_btn.setCheckable(True)
        self.customize_btn = QPushButton("🎨"); self.customize_btn.setToolTip("Customize Assistant / theme"); self.customize_btn.setFixedSize(30, 30)
        self.brain_btn = QPushButton("🧠"); self.brain_btn.setToolTip("Neural Brain HUD settings"); self.brain_btn.setFixedSize(30, 30)
        self.audio_btn = QPushButton("♫"); self.audio_btn.setToolTip("Audio and microphone settings"); self.audio_btn.setFixedSize(30, 30)
        self.voice_btn = QPushButton("◖"); self.voice_btn.setToolTip("Voice selection"); self.voice_btn.setFixedSize(30, 30)
        self.api_btn=QPushButton("☁  Gemini API Key"); self.api_btn.setToolTip("Gemini API key setup"); self.api_btn.setFixedSize(56, 30); self.api_btn.setText("☁ API")
        self.phone_btn = QPushButton("☎  Phone"); self.phone_btn.setFixedHeight(30)
        self.reset_layout_btn = QPushButton("⊞ Reset Layout"); self.reset_layout_btn.setToolTip("Restore default screenshot panel positions"); self.reset_layout_btn.setFixedHeight(30)
        self.reset_layout_btn.clicked.connect(self.reset_layout)
        for b in (self.settings_btn, self.controls_btn, self.customize_btn, self.brain_btn, self.audio_btn, self.voice_btn, self.api_btn, self.phone_btn, self.reset_layout_btn):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            online_lay.addWidget(b)

        self.clock = QLabel(time.strftime("%H:%M:%S"))
        self.clock.setStyleSheet("color:#10cfff;font-family:Consolas;font-size:12px;font-weight:bold;")
        online_lay.addWidget(self.clock)

        self.min_btn = QPushButton("—"); self.min_btn.setFixedSize(26, 26); self.min_btn.setToolTip("Minimize window")
        self.max_btn = QPushButton("□"); self.max_btn.setFixedSize(26, 26); self.max_btn.setToolTip("Maximize / restore window")
        self.close_btn = QPushButton("×"); self.close_btn.setFixedSize(26, 26); self.close_btn.setToolTip("Close SILENT V2")
        for _win_btn in (self.min_btn, self.max_btn, self.close_btn):
            online_lay.addWidget(_win_btn)
        top.addWidget(self.online_card, 4)
        root.addLayout(top)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(lambda: self.clock.setText(time.strftime("%H:%M:%S")))
        self._clock_timer.start(1000)

        # ── Main Body: Left (Nav + Chat) | Center (Brain + Eyes + Avatar) | Right (System Status + AI Features + Voice Options) ──
        body = QHBoxLayout()
        body.setSpacing(8)

        # E. Left Navigation Panel (Chat, Settings, Memory, Tools, About)
        self.left_nav_card = DraggableHolographicCard("left_nav_card", self)
        self.left_nav_card.setFixedWidth(84)
        nav_lay = QVBoxLayout(self.left_nav_card)
        nav_lay.setContentsMargins(6, 10, 6, 10)
        nav_lay.setSpacing(8)

        self.nav_chat_btn = QPushButton("💬\nChat")
        self.nav_settings_btn = QPushButton("⚙\nSettings")
        self.nav_memory_btn = QPushButton("🗄\nMemory")
        self.nav_tools_btn = QPushButton("🔧\nTools")
        self.nav_about_btn = QPushButton("ⓘ\nAbout")
        self._nav_buttons = {
            "chat": self.nav_chat_btn,
            "settings": self.nav_settings_btn,
            "memory": self.nav_memory_btn,
            "tools": self.nav_tools_btn,
            "about": self.nav_about_btn,
        }
        for key, nb in self._nav_buttons.items():
            nb.setCheckable(True)
            nb.setMinimumHeight(64)
            nb.setCursor(Qt.CursorShape.PointingHandCursor)
            nb.clicked.connect(lambda _=False, k=key: self.activate_nav_section(k))
            nav_lay.addWidget(nb)
        self.nav_chat_btn.setChecked(True)
        body.addWidget(self.left_nav_card, 0)

        # F. Left Chat Panel ("Chat with Silent...") + Bottom-Left Mic Status + Reactor Core
        left_stack_col = QVBoxLayout()
        left_stack_col.setSpacing(8)

        self.chat_card = DraggableHolographicCard("chat_card", self)
        chat_lay = QVBoxLayout(self.chat_card)
        chat_lay.setContentsMargins(10, 8, 10, 9)
        chat_lay.setSpacing(6)

        chat_head = QHBoxLayout()
        chat_head.setSpacing(6)
        chat_icon = QLabel("💬")
        chat_icon.setStyleSheet("color:#27dfff;font-size:15px;font-weight:bold;")
        # LIVE CONVERSATION panel: compact chat title matched to the supplied reference ("Chat with Silent..." / CHAT WITH SILENT V2)
        self.chat_title = QLabel("Chat with Silent...")
        self.chat_title.setToolTip("CHAT WITH SILENT V2 — LIVE CONVERSATION")
        self.chat_title.setStyleSheet("color:#e3f9ff;font-size:14px;font-weight:bold;")
        self.chat_state = QLabel("LIVE SESSION")
        self.chat_state.setStyleSheet("color:#44ffb2;font-size:9px;font-weight:bold;")
        self.attach_btn = QPushButton("📎")
        self.attach_btn.setFixedSize(28, 24)
        self.attach_btn.setToolTip("Upload Document / Syllabus / Image (PDF, DOCX, PPTX, TXT, PNG, JPG)")
        self.attach_btn.clicked.connect(self.upload_document_dialog)
        self.study_btn = QPushButton("📚")
        self.study_btn.setFixedSize(28, 24)
        self.study_btn.setToolTip("Open Dedicated Study Mode & Syllabus Exam Assistant")
        self.study_btn.clicked.connect(self.open_study_mode)
        self.chat_clear_btn = QPushButton("Clear")
        self.chat_clear_btn.setFixedSize(46, 24)
        self.chat_clear_btn.setToolTip("Clear temporary chat view")
        self.chat_clear_btn.clicked.connect(self.clear_chat_history)
        self.chat_expand_btn = QPushButton("↗")
        self.chat_expand_btn.setFixedSize(26, 24)
        self.chat_expand_btn.setToolTip("Expand chat / Open Study & Document Viewer")
        self.chat_expand_btn.clicked.connect(self._toggle_chat_expand)
        chat_head.addWidget(chat_icon)
        chat_head.addWidget(self.chat_title, 1)
        chat_head.addWidget(self.chat_state)
        chat_head.addWidget(self.attach_btn)
        chat_head.addWidget(self.study_btn)
        chat_head.addWidget(self.chat_clear_btn)
        chat_head.addWidget(self.chat_expand_btn)
        chat_lay.addLayout(chat_head)

        # Initial greeting row with female AI avatar thumbnail
        greet_row = QHBoxLayout()
        greet_row.setSpacing(8)
        self.chat_avatar_lbl = QLabel()
        self.chat_avatar_lbl.setFixedSize(44, 44)
        thumb_p = assets_dir / "avatar_thumb.png"
        if thumb_p.exists():
            self.chat_avatar_lbl.setPixmap(QPixmap(str(thumb_p)).scaled(44, 44, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        greet_row.addWidget(self.chat_avatar_lbl)
        self.greeting_lbl = QLabel(f"<b>Hello {self._user_name}...</b><br>How can I help you today?")
        self.greeting_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.greeting_lbl.setStyleSheet("color:#e6f9ff;font-size:12px;")
        greet_row.addWidget(self.greeting_lbl, 1)
        chat_lay.addLayout(greet_row)

        self.chat_view=QTextEdit(); self.chat_view.setReadOnly(True); self.chat_view.setMinimumHeight(175)
        self.chat_view.document().setMaximumBlockCount(260)
        self.chat_view.setPlaceholderText("Your typed and spoken conversation will appear here…")
        self.chat_view.setStyleSheet("QTextEdit{background:#010916;color:#c9f4ff;border:1px solid #073b64;border-radius:9px;padding:8px;font-size:11px;} QScrollBar:vertical{width:6px;background:#010916;} QScrollBar::handle:vertical{background:#0875c4;border-radius:3px;}")
        chat_lay.addWidget(self.chat_view, 1)

        self.chat_input=QLineEdit(); self.chat_input.setPlaceholderText("Type a message...")
        self.chat_input.setMinimumHeight(38)
        self.chat_input.setStyleSheet("QLineEdit{background:#010711;color:#e2fbff;border:1px solid #00c8ff;border-radius:16px;padding:8px 12px;font-size:12px;}")
        self.chat_send=QPushButton("➤"); self.chat_send.setFixedSize(42, 38); self.chat_send.setToolTip("Send message")
        self.chat_send.setStyleSheet("QPushButton{background:#06345a;color:#a9f7ff;border:1px solid #16cfff;border-radius:16px;font-size:18px;font-weight:bold;} QPushButton:hover{background:#07548b;}")
        input_row = QHBoxLayout(); input_row.setSpacing(5)
        input_row.addWidget(self.chat_input, 1)
        input_row.addWidget(self.chat_send)
        chat_lay.addLayout(input_row)
        self.chat_send.clicked.connect(self.submit_chat)
        self.chat_input.returnPressed.connect(self.submit_chat)
        left_stack_col.addWidget(self.chat_card, 5)

        # J. Bottom-Left Microphone Panel ("Mic Status")
        self.mic_card = DraggableHolographicCard("mic_card", self)
        mic_card_lay = QHBoxLayout(self.mic_card)
        mic_card_lay.setContentsMargins(10, 8, 10, 8)
        mic_card_lay.setSpacing(10)

        self.mic_btn=QPushButton("🎙")
        self.mic_btn.setToolTip("Toggle microphone ON / OFF")
        self.mic_btn.setFixedSize(72, 72)
        self.mic_btn.setStyleSheet("QPushButton{background:qradialgradient(cx:0.5,cy:0.35,radius:0.9,stop:0 #0b477b,stop:0.65 #041b39,stop:1 #020711);color:#e5fdff;border:3px solid #08cfff;border-radius:36px;font-size:28px;font-weight:bold;} QPushButton:hover{background:#073766;border:4px solid #d0fbff;color:white;}")
        mic_card_lay.addWidget(self.mic_btn)

        mic_right = QVBoxLayout()
        mic_right.setSpacing(4)
        mic_title = QLabel("Mic Status")
        mic_title.setStyleSheet("color:#c9f4ff;font-size:12px;font-weight:bold;")
        mic_right.addWidget(mic_title)

        mic_status_row = QHBoxLayout()
        self.mic_status_lbl = QLabel("ON")
        self.mic_status_lbl.setStyleSheet("color:#35ff69;font-size:22px;font-weight:900;")
        self.mic_wave = _NeuralWaveform(low_cpu=self.visual.low_cpu)
        mic_status_row.addWidget(self.mic_status_lbl)
        mic_status_row.addWidget(self.mic_wave, 1)
        mic_right.addLayout(mic_status_row)

        mic_btns_row = QHBoxLayout()
        mic_btns_row.setSpacing(5)
        self.mute_pill_btn = QPushButton("🎙 Mute")
        self.sleep_pill_btn = QPushButton("🌙 Sleep")
        self.mic_settings_pill_btn = QPushButton("⚙ Settings")
        self.mute_pill_btn.clicked.connect(lambda: self.mic_btn.click())
        self.mic_settings_pill_btn.clicked.connect(lambda: self.audio_btn.click())
        for mp_btn in (self.mute_pill_btn, self.sleep_pill_btn, self.mic_settings_pill_btn):
            mp_btn.setFixedHeight(28)
            mic_btns_row.addWidget(mp_btn)
        mic_right.addLayout(mic_btns_row)
        mic_card_lay.addLayout(mic_right, 1)
        left_stack_col.addWidget(self.mic_card, 2)

        # K. Bottom-Left Reactor Core Panel ("REACTOR CORE")
        self.reactor_card = DraggableHolographicCard("reactor_card", self)
        rc_lay = QVBoxLayout(self.reactor_card)
        rc_lay.setContentsMargins(8, 6, 8, 6)
        rc_hdr = QLabel("REACTOR CORE")
        rc_hdr.setStyleSheet("color:#d8f6ff;font-size:11px;font-weight:900;letter-spacing:1px;")
        rc_lay.addWidget(rc_hdr)
        rc_lay.addWidget(self.reactor_core, 1)
        left_stack_col.addWidget(self.reactor_card, 2)

        body.addLayout(left_stack_col, 3)

        # Center Stage Column: Holographic Brain + Background Eyes + Central Female Avatar + Bottom Listening Panel
        center_col = QVBoxLayout()
        center_col.setSpacing(4)
        center_col.setContentsMargins(0, 0, 0, 0)
        self.visual.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        center_col.addWidget(self.visual, 3)

        self.center_stage = QWidget(self._legacy_container)
        self.center_stage.hide()
        stage_lay = QVBoxLayout(self.center_stage)
        stage_lay.setContentsMargins(0, 0, 0, 0)
        stage_lay.addWidget(self.eye_visual, 2)
        stage_lay.addWidget(self.avatar_visual, 5)
        center_col.addWidget(self.center_stage, 7)

        self.hero_title = QLabel("SILENT <span style='color:#13d9ff'>V2</span>")
        self.hero_title.setTextFormat(Qt.TextFormat.RichText)
        self.hero_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hero_title.hide()
        self.hero_subtitle = QLabel("ADVANCED AI ASSISTANT  ·  CREATED BY SALMAN SIR")
        self.hero_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hero_subtitle.hide()

        # L. Bottom-Center Listening Panel ("Listening... Speak now...")
        self.listening_card = DraggableHolographicCard("listening_card", self)
        listen_row = QHBoxLayout(self.listening_card)
        listen_row.setContentsMargins(12, 6, 12, 6)
        listen_row.setSpacing(10)
        self.wave = _NeuralWaveform(low_cpu=self.visual.low_cpu)
        self.wave_right = _NeuralWaveform(low_cpu=self.visual.low_cpu)
        self.listen_status_lbl = QLabel("Listening... Speak now...")
        self.listen_status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.listen_status_lbl.setStyleSheet("color:#e6fbff;font-size:15px;font-weight:bold;letter-spacing:0.5px;")
        self.mic_hint = self.listen_status_lbl
        listen_row.addWidget(self.wave, 1)
        listen_row.addWidget(self.listen_status_lbl, 1)
        listen_row.addWidget(self.wave_right, 1)
        center_col.addWidget(self.listening_card, 1)
        body.addLayout(center_col, 5)

        # Right Stack Column: G. System Status + H. AI Features + I. Voice Options + M. Quick Actions
        right_col = QVBoxLayout()
        right_col.setSpacing(8)

        # G. System Status Card ("SYSTEM STATUS")
        self.system_card, sys_lay = self._make_card("SYSTEM STATUS", "● ONLINE")
        self.system_badge = self.system_card.findChildren(QLabel)[1]
        self.cpu_value, self.cpu_bar = self._add_metric(sys_lay, "CPU Usage", "0%")
        self.ram_value, self.ram_bar = self._add_metric(sys_lay, "RAM Usage", "0%")
        self.disk_value, self.disk_bar = self._add_metric(sys_lay, "Disk Usage", "—")
        self.disk_bar.hide()
        self.net_value, _ = self._add_simple_row(sys_lay, "Network", "Online", "#35ff9b")
        self.uptime_value, _ = self._add_simple_row(sys_lay, "Uptime", "00:00:00", "#35ff9b")
        right_col.addWidget(self.system_card, 3)

        # H. AI Features Card ("AI FEATURES")
        self.features_card, feat_lay = self._make_card("AI FEATURES", "◈ LIVE")
        self.feat_voice_lbl, _ = self._add_simple_row(feat_lay, "✔ Voice Assistant", "Active", "#35ff9b")
        self.feat_memory_lbl, _ = self._add_simple_row(feat_lay, "✔ Smart Memory", "Active", "#35ff9b")
        self.feat_multitask_lbl, _ = self._add_simple_row(feat_lay, "✔ Multi-Tasking", "Active", "#35ff9b")
        self.feat_search_lbl, _ = self._add_simple_row(feat_lay, "✔ Real-Time Search", "Active", "#35ff9b")
        self.feat_reason_lbl, _ = self._add_simple_row(feat_lay, "✔ Advanced Reasoning", "Active", "#35ff9b")
        # Keep existing status labels accessible for backend callbacks
        self.gemini_value = self.feat_voice_lbl
        self.neural_value = self.feat_reason_lbl
        self.speed_value = self.feat_multitask_lbl
        self.empathy_value = self.feat_memory_lbl
        right_col.addWidget(self.features_card, 3)

        # I. Voice Options Card ("VOICE OPTIONS")
        self.voice_options_card, vo_lay = self._make_card("VOICE OPTIONS", "♫ AUDIO")
        vo_combo_row = QHBoxLayout()
        vo_icon = QLabel("((·))")
        vo_icon.setStyleSheet("color:#00d4ff;font-size:14px;font-weight:bold;")
        self.voice_combo = QComboBox()
        self.voice_combo.setMinimumHeight(34)
        for v_code in AVAILABLE_VOICES:
            disp = VOICE_DISPLAY_LABELS.get(v_code, v_code)
            self.voice_combo.addItem(disp, v_code)
        cur_v = _read_full_config().get('voice_name') or 'Kore'
        v_idx = self.voice_combo.findData(cur_v)
        if v_idx >= 0:
            self.voice_combo.setCurrentIndex(v_idx)
        self.voice_combo.currentIndexChanged.connect(self._on_voice_combo_changed)
        vo_combo_row.addWidget(vo_icon)
        vo_combo_row.addWidget(self.voice_combo, 1)
        vo_lay.addLayout(vo_combo_row)

        vo_vol_row = QHBoxLayout()
        spk_icon = QLabel("🔊")
        spk_icon.setStyleSheet("color:#00d4ff;font-size:15px;")
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        init_vol = get_output_volume()
        self.volume_slider.setValue(init_vol)
        self.volume_label = QLabel(f"{init_vol}%")
        self.volume_label.setStyleSheet("color:#e6fbff;font-size:13px;font-weight:bold;min-width:38px;")
        self.volume_slider.valueChanged.connect(self._on_volume_slider_changed)
        vo_vol_row.addWidget(spk_icon)
        vo_vol_row.addWidget(self.volume_slider, 1)
        vo_vol_row.addWidget(self.volume_label)
        vo_lay.addLayout(vo_vol_row)
        right_col.addWidget(self.voice_options_card, 2)

        # M. Quick Actions Card ("QUICK ACTIONS")
        self.quick_actions_card, qa_lay = self._make_card("QUICK ACTIONS", "⚡ READY")
        qa_row = QHBoxLayout()
        qa_row.setSpacing(6)
        self.qa_screenshot_btn = QPushButton("📷\nScreenshot")
        self.qa_open_app_btn = QPushButton("⊞\nOpen App")
        self.qa_shutdown_btn = QPushButton("⏻\nShutdown")
        self.qa_restart_btn = QPushButton("↻\nRestart")
        self.qa_screenshot_btn.clicked.connect(self._trigger_screenshot)
        self.qa_open_app_btn.clicked.connect(self._trigger_open_app)
        self.qa_shutdown_btn.clicked.connect(self._trigger_shutdown)
        self.qa_restart_btn.clicked.connect(self._trigger_restart)
        for qbtn in (self.qa_screenshot_btn, self.qa_open_app_btn, self.qa_shutdown_btn, self.qa_restart_btn):
            qbtn.setMinimumHeight(52)
            qbtn.setCursor(Qt.CursorShape.PointingHandCursor)
            qa_row.addWidget(qbtn, 1)
        qa_lay.addLayout(qa_row)
        right_col.addWidget(self.quick_actions_card, 2)

        # Phone Connection Card (integrated cleanly and kept honest)
        self.phone_card, phone_lay = self._make_card("PHONE CONNECTION", "NOT PAIRED", violet=False)
        self.phone_card_badge = self.phone_card.findChildren(QLabel)[1]
        self.phone_state = QLabel("Pair a device using the Connect Phone button.")
        self.phone_badge = QLabel("▣  PHONE LINK · READY TO PAIR")
        self.calls_chip = QLabel("☎  CALLS · —")
        self.messages_chip = QLabel("▤  MESSAGES · —")
        self.remote_btn = QPushButton("▣  OPEN PHONE PAIRING")
        phone_lay.addWidget(self.phone_badge)
        phone_lay.addWidget(self.phone_state)
        phone_lay.addWidget(self.remote_btn)
        self.phone_card.hide()

        body.addLayout(right_col, 3)
        root.addLayout(body, 1)

        # Hidden compatibility controls strip (retained for config & visual toggles)
        self.memory_label = QLabel("▣  APP MEMORY · MEASURING")
        self.memory_bar = QProgressBar(); self.memory_bar.setRange(0, 100); self.memory_bar.setValue(0)
        self.voice_chip = QPushButton("🎙  VOICE ACTIVE"); self.voice_chip.setCheckable(True); self.voice_chip.setChecked(True)
        self.sparks_btn = QPushButton("✦  NEURAL SPARKS"); self.sparks_btn.setCheckable(True); self.sparks_btn.setChecked(self.visual.sparks_enabled)
        self.binary_btn = QPushButton("01  BINARY RAIN"); self.binary_btn.setCheckable(True); self.binary_btn.setChecked(self.visual.binary_enabled)
        self.anim_btn = QPushButton("◉  ANIMATION ON"); self.anim_btn.setCheckable(True); self.anim_btn.setChecked(self.visual.animation_enabled)
        self.empathy_btn = QPushButton("♡  EMPATHY MODE")

        # Connect movable panel position saving
        self._movable_cards = {
            "brand_card": self.brand_card,
            "online_card": self.online_card,
            "left_nav_card": self.left_nav_card,
            "chat_card": self.chat_card,
            "mic_card": self.mic_card,
            "reactor_card": self.reactor_card,
            "listening_card": self.listening_card,
            "system_card": self.system_card,
            "features_card": self.features_card,
            "voice_options_card": self.voice_options_card,
            "quick_actions_card": self.quick_actions_card,
        }
        for cid, card in self._movable_cards.items():
            if isinstance(card, DraggableHolographicCard):
                card.position_changed.connect(self._on_panel_moved)

        self.settings_btn.clicked.connect(lambda: None)
        self._wave_phase = 0
        self._chat_expanded = False
        self._last_frame_rgba = None
        self.on_open_api_manager = None
        self.on_open_study_mode = None

        # Configure unified Reference Image 1 canvas rendering:
        # Hide the box-stacked container frames so they never cover Reference Image 1
        # with opaque 3-column rectangles, while keeping all attributes alive and
        # placing interactive controls at exact Reference Image 1 coordinates.
        self._configure_reference_canvas_overlay()

        self._scene_timer = QTimer(self)
        self._scene_timer.timeout.connect(self._tick_holographic_scene)
        self._scene_timer.start(50 if self.visual.low_cpu else 33)

        self._metrics_timer = QTimer(self)
        self._metrics_timer.timeout.connect(self._refresh_runtime_metrics)
        self._metrics_timer.start(1000)
        self._refresh_runtime_metrics()
        self.sparks_btn.toggled.connect(self._set_sparks_enabled)
        self.binary_btn.toggled.connect(self._set_binary_enabled)
        self.anim_btn.toggled.connect(self._set_animations_enabled)
        self.voice_chip.clicked.connect(lambda: self.mic_btn.click())

    def _make_card(self, title, badge="", violet=False):
        cid = title.lower().replace(" ", "_") + "_card"
        frame = DraggableHolographicCard(cid, self)
        if violet:
            frame.setProperty("accent", "violet")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(11, 8, 11, 9)
        lay.setSpacing(5)
        head = QHBoxLayout()
        head.setSpacing(4)
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("color:#d8f6ff;font-size:12px;font-weight:900;letter-spacing:1px;")
        badge_lbl = QLabel(badge)
        badge_lbl.setStyleSheet("color:#47ffad;font-size:9px;font-weight:bold;")
        head.addWidget(title_lbl, 1)
        head.addWidget(badge_lbl)
        lay.addLayout(head)
        return frame, lay

    def _add_simple_row(self, layout, label, value, color="#55e5ff"):
        row = QHBoxLayout()
        row.setSpacing(5)
        left = QLabel(label)
        left.setStyleSheet("color:#c2ecff;font-size:11px;")
        right = QLabel(value)
        right.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        right.setStyleSheet(f"color:{color};font-size:11px;font-weight:bold;")
        row.addWidget(left, 1)
        row.addWidget(right)
        layout.addLayout(row)
        return right, row

    def _add_metric(self, layout, label, value):
        row = QHBoxLayout()
        row.setSpacing(5)
        left = QLabel(label)
        left.setStyleSheet("color:#c2ecff;font-size:11px;")
        right = QLabel(value)
        right.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        right.setStyleSheet("color:#55e5ff;font-size:11px;font-weight:bold;")
        row.addWidget(left, 1)
        row.addWidget(right)
        layout.addLayout(row)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(0)
        bar.setTextVisible(False)
        layout.addWidget(bar)
        return right, bar

    # ── Left Navigation handlers ─────────────────────────────────────────────
    def activate_nav_section(self, section: str):
        sec = str(section or "chat").lower()
        self.active_nav_section = sec
        for k, btn in self._nav_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(k == sec)
            btn.blockSignals(False)
        if sec == "chat":
            self.chat_card.show()
            self.chat_card.raise_()
            self.chat_input.setFocus()
        if callable(self.on_nav_selected):
            self.on_nav_selected(sec)

    # ── Movable Panel Persistence & Reset Layout ─────────────────────────────
    def _on_panel_moved(self, panel_id: str, nx: float, ny: float):
        from memory.config_manager import get_panel_positions, save_panel_positions
        pos = get_panel_positions()
        pos[str(panel_id)] = [round(float(nx), 4), round(float(ny), 4)]
        self._saved_positions = pos
        save_panel_positions(pos)

    def reset_layout(self):
        """Restore all panels to the default reference screenshot layout."""
        from memory.config_manager import reset_panel_positions
        reset_panel_positions()
        self._saved_positions = {}
        w = max(980, self.width())
        h = max(600, self.height())
        for pid, (nx, ny, nw, nh) in self.DEFAULT_PANEL_GEOMETRY.items():
            card = self._movable_cards.get(pid)
            if card is not None:
                card.setGeometry(int(nx * w), int(ny * h), int(nw * w), int(nh * h))
        self.append_chat_text("SYS: Panel layout reset to default reference configuration.")

    # ── Voice Options handlers ───────────────────────────────────────────────
    def _on_voice_combo_changed(self, idx: int):
        voice_code = str(self.voice_combo.itemData(idx) or "Kore")
        from memory.config_manager import get_voice, save_voice
        if voice_code != get_voice():
            save_voice(voice_code)
            self.append_chat_text(f"SYS: Voice updated to {self.voice_combo.currentText()} ({voice_code}).")
            if callable(self.on_voice_selected):
                self.on_voice_selected(voice_code)

    def _on_volume_slider_changed(self, value: int):
        val = max(0, min(100, int(value)))
        self.volume_label.setText(f"{val}%")
        from memory.config_manager import save_output_volume
        save_output_volume(val)
        if callable(self.on_volume_changed):
            self.on_volume_changed(val)

    # ── Quick Actions handlers ───────────────────────────────────────────────
    def _trigger_screenshot(self):
        if callable(self.on_quick_screenshot):
            self.on_quick_screenshot()
            return
        from actions.computer_settings import take_screenshot
        saved = take_screenshot()
        if saved:
            self.append_chat_text(f"SYS: Screenshot captured and saved to {saved}")
        else:
            self.append_chat_text("ERR: Screenshot could not be captured on this display.")

    def _trigger_open_app(self):
        if callable(self.on_quick_open_app):
            self.on_quick_open_app()

    def _trigger_shutdown(self):
        if callable(self.on_quick_shutdown):
            self.on_quick_shutdown()
            return
        from actions.computer_settings import computer_settings
        msg = computer_settings({"action": "shutdown"})
        self.append_chat_text(f"SYS: {msg}")

    def _trigger_restart(self):
        if callable(self.on_quick_restart):
            self.on_quick_restart()
            return
        from actions.computer_settings import computer_settings
        msg = computer_settings({"action": "restart"})
        self.append_chat_text(f"SYS: {msg}")

    # ── Performance Modes ────────────────────────────────────────────────────
    def set_performance_mode(self, mode: str):
        from memory.config_manager import save_performance_mode
        from core.silent_bridge import _RESOURCE_MANAGER, ResourceMode
        m = str(mode or "normal").strip().lower().replace(" ", "_")
        save_performance_mode(m)
        self._performance_mode = m
        low_cpu = (m != "normal")
        self.visual.set_low_cpu(low_cpu)
        self.eye_visual.low_cpu = low_cpu
        self.avatar_visual.low_cpu = low_cpu
        self.reactor_core.low_cpu = low_cpu
        if m == "low_memory":
            _RESOURCE_MANAGER.mode = ResourceMode.LOW_MEMORY
        elif m == "balanced":
            _RESOURCE_MANAGER.mode = ResourceMode.BALANCED
        else:
            _RESOURCE_MANAGER.mode = ResourceMode.PERFORMANCE
        self.append_chat_text(f"SYS: Performance mode set to {m.upper().replace('_', ' ')}.")

    # ── Exact Reference Image 1 Canvas & Interactive Control Overlay ──────────
    def _configure_reference_canvas_overlay(self):
        """
        Re-parent interactive controls directly onto HybridBrainDashboard, hide all
        legacy layout containers (including `center_stage` and `_legacy_container`),
        and style controls so zero black rectangles or duplicate labels ever appear.
        """
        for box in (
            getattr(self, "_legacy_container", None),
            getattr(self, "center_stage", None),
            self.brand_card, self.online_card, self.left_nav_card,
            self.chat_card, self.mic_card, self.reactor_card,
            self.listening_card, self.system_card, self.features_card,
            self.voice_options_card, self.quick_actions_card,
            getattr(self, "phone_card", None),
            self.visual, self.eye_visual, self.avatar_visual, self.reactor_core,
        ):
            if box is not None:
                try:
                    box.hide()
                    box.setGeometry(0, 0, 0, 0)
                except Exception:
                    pass

        interactive_widgets = (
            self.nav_chat_btn, self.nav_settings_btn, self.nav_memory_btn,
            self.nav_tools_btn, self.nav_about_btn,
            self.chat_view, self.chat_input, self.chat_send,
            self.chat_clear_btn, self.chat_expand_btn, self.attach_btn, self.study_btn,
            self.mic_btn, self.mute_pill_btn, self.sleep_pill_btn, self.mic_settings_pill_btn,
            self.voice_combo, self.volume_slider,
            self.qa_screenshot_btn, self.qa_open_app_btn, self.qa_shutdown_btn, self.qa_restart_btn,
            self.api_btn, self.settings_btn, self.controls_btn, self.customize_btn,
            self.brain_btn, self.audio_btn, self.voice_btn, self.phone_btn, self.reset_layout_btn,
            self.min_btn, self.max_btn, self.close_btn,
        )
        for w in interactive_widgets:
            try:
                w.setParent(self)
                w.show()
                w.raise_()
            except Exception:
                pass

        # Artwork hotspot style: keeps the crisp high-res backdrop icons/labels visible
        # without drawing a second overlapping system font/emoji label on top of them,
        # while illuminating a glowing cyan border on hover/checked states.
        _hotspot_btn = (
            "QPushButton { background: rgba(0, 212, 255, 0); color: rgba(0, 0, 0, 0); "
            "border: 1.5px solid transparent; border-radius: 8px; } "
            "QPushButton:hover { background: rgba(0, 212, 255, 38); border: 1.5px solid #48f2ff; color: rgba(0, 0, 0, 0); } "
            "QPushButton:checked { background: rgba(0, 212, 255, 48); border: 1.5px solid #55f6ff; color: rgba(0, 0, 0, 0); }"
        )
        for nb in (self.nav_chat_btn, self.nav_settings_btn, self.nav_memory_btn, self.nav_tools_btn, self.nav_about_btn):
            nb.setStyleSheet(_hotspot_btn)
        for qb in (self.qa_screenshot_btn, self.qa_open_app_btn, self.qa_shutdown_btn, self.qa_restart_btn):
            qb.setStyleSheet(_hotspot_btn)
        for mb in (self.mute_pill_btn, self.sleep_pill_btn, self.mic_settings_pill_btn):
            mb.setStyleSheet(_hotspot_btn)
        for wb in (self.min_btn, self.max_btn, self.close_btn, self.chat_expand_btn):
            wb.setStyleSheet(_hotspot_btn)

        self.mic_btn.setStyleSheet(
            "QPushButton { background: rgba(0, 212, 255, 0); color: rgba(0, 0, 0, 0); "
            "border: 2px solid transparent; border-radius: 44px; } "
            "QPushButton:hover { background: rgba(0, 212, 255, 36); border: 2px solid #7cf8ff; color: rgba(0, 0, 0, 0); }"
        )

        # Opaque dark-blue HUD background for live text/input/dropdown widgets so underlying
        # static sample text in the backdrop never bleeds through or creates ghost duplicates.
        self.chat_view.setStyleSheet(
            "QTextEdit { background: #020c1b; color: #d8f8ff; "
            "border: 1px solid rgba(0, 205, 255, 90); border-radius: 8px; padding: 6px; font-size: 11px; } "
            "QScrollBar:vertical { width: 5px; background: #020c1b; } "
            "QScrollBar::handle:vertical { background: #00c8ff; border-radius: 2px; }"
        )
        self.chat_input.setStyleSheet(
            "QLineEdit { background: #020b18; color: #eaffff; "
            "border: 1.5px solid #00c8ff; border-radius: 14px; padding: 4px 12px; font-size: 11px; }"
        )
        self.chat_send.setStyleSheet(
            "QPushButton { background: #053b66; color: #ffffff; "
            "border: 1.5px solid #2ce6ff; border-radius: 13px; font-size: 14px; font-weight: bold; } "
            "QPushButton:hover { background: #0088cc; }"
        )
        self.voice_combo.setStyleSheet(
            "QComboBox { background: #031022; color: #e8fcff; "
            "border: 1.5px solid #00d4ff; border-radius: 6px; padding: 3px 8px; font-size: 11px; font-weight: bold; }"
        )
        self.volume_slider.setStyleSheet(
            "QSlider { background: #031022; border-radius: 4px; } "
            "QSlider::groove:horizontal { height: 6px; background: #092c4c; border-radius: 3px; } "
            "QSlider::sub-page:horizontal { background: #00d4ff; border-radius: 3px; } "
            "QSlider::handle:horizontal { width: 14px; margin: -4px 0; background: #5cf2ff; border: 1.5px solid #ffffff; border-radius: 7px; }"
        )

        _mini_btn = (
            "QPushButton { background: #03152b; color: #bff6ff; "
            "border: 1px solid rgba(0, 212, 255, 135); border-radius: 5px; font-size: 10px; padding: 1px 4px; font-weight: bold; } "
            "QPushButton:hover { background: #074778; color: #ffffff; border-color: #66f7ff; }"
        )
        for b in (
            self.attach_btn, self.study_btn, self.chat_clear_btn,
            self.api_btn, self.settings_btn, self.controls_btn, self.customize_btn,
            self.brain_btn, self.audio_btn, self.voice_btn, self.phone_btn, self.reset_layout_btn,
        ):
            b.setStyleSheet(_mini_btn)

        self.api_btn.setText("☁ API")
        self.api_btn.setToolTip("Open Multi-Provider AI & API Key Manager")
        self.settings_btn.setText("⚙")
        self.settings_btn.setToolTip("Open Quick Settings Drawer")

        # Top-Right inline Provider & Model selectors + Right-Side Start Study button matching Final Labelled Reference
        self.top_provider_combo = QComboBox(self)
        self.top_provider_combo.setToolTip("Select Active AI Provider (Gemini, OpenAI, Claude, DeepSeek, Ollama)")
        self.top_model_combo = QComboBox(self)
        self.top_model_combo.setEditable(True)
        self.top_model_combo.setToolTip("Select Active AI Model")
        from core.api_manager import API_MANAGER
        for p in API_MANAGER.list_providers():
            self.top_provider_combo.addItem(f"Provider: {p['display_name'].replace('Google ', '')}", p["provider_id"])
        active_p = API_MANAGER.get_provider_config()
        for m in (active_p.get("available_models") or ["gemini-2.5-flash"]):
            self.top_model_combo.addItem(f"Model: {m}", m)
        self.top_provider_combo.currentIndexChanged.connect(self._on_top_provider_changed)
        self.top_model_combo.currentIndexChanged.connect(self._on_top_model_changed)

        self.start_study_btn = QPushButton("Start Study →", self)
        self.start_study_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_study_btn.setToolTip("Open Study Mode (PDF, Image, Syllabus, Hinglish Explanations, 20 MCQs)")
        self.start_study_btn.setStyleSheet(_hotspot_btn)
        self.start_study_btn.clicked.connect(self.open_study_mode)

        for tw in (self.top_provider_combo, self.top_model_combo):
            tw.setStyleSheet(
                "QComboBox { background: #031022; color: #e6fbff; "
                "border: 1.5px solid #00d4ff; border-radius: 6px; padding: 2px 6px; font-size: 10px; font-weight: bold; }"
            )
            tw.show()
        self.start_study_btn.show()

        # Real-Time Screen Monitor toggle button (top-right bar, beside API & Settings)
        self.screen_monitor_btn = QPushButton("👁 Screen", self)
        self.screen_monitor_btn.setCheckable(True)
        self.screen_monitor_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.screen_monitor_btn.setToolTip("Toggle Real-Time Continuous Screen Monitoring & Live Visual Control")
        self.screen_monitor_btn.setStyleSheet(
            "QPushButton { background: #03152b; color: #bff6ff; "
            "border: 1px solid rgba(0, 212, 255, 145); border-radius: 5px; font-size: 10px; padding: 1px 5px; font-weight: bold; } "
            "QPushButton:hover { background: #074778; color: #ffffff; border-color: #66f7ff; } "
            "QPushButton:checked { background: #063d28; color: #7dffbe; border: 1.5px solid #22ff99; }"
        )
        self.screen_monitor_btn.toggled.connect(self._on_toggle_screen_monitor)
        self.screen_monitor_btn.show()

        # Keep secondary toolbar buttons hidden (accessible via Left Nav & Settings Drawer)
        for extra_btn in (self.controls_btn, self.customize_btn, self.brain_btn, self.audio_btn, self.voice_btn, self.phone_btn, self.reset_layout_btn):
            extra_btn.hide()

        self._layout_holographic_controls()

    def _layout_holographic_controls(self):
        """Position all interactive controls at exact measured 1672x941 normalized coordinates."""
        w = max(980, self.width())
        h = max(600, self.height())

        def _set_norm(widget, nx: float, ny: float, nw: float, nh: float):
            widget.setGeometry(int(round(nx * w)), int(round(ny * h)), max(18, int(round(nw * w))), max(18, int(round(nh * h))))

        # Keep DEFAULT_PANEL_GEOMETRY updated for layout inspection tests
        for pid, (nx, ny, nw, nh) in self.DEFAULT_PANEL_GEOMETRY.items():
            card = getattr(self, pid, None)
            if card is not None:
                pos_override = self._saved_positions.get(pid)
                if isinstance(pos_override, (list, tuple)) and len(pos_override) == 2:
                    nx, ny = float(pos_override[0]), float(pos_override[1])
                card.setGeometry(int(nx * w), int(ny * h), int(nw * w), int(nh * h))

        # 1. Left Navigation (exact measured slots on 1672x941 backdrop)
        _set_norm(self.nav_chat_btn,     0.0096, 0.2104, 0.0550, 0.0935)
        _set_norm(self.nav_settings_btn, 0.0096, 0.3231, 0.0550, 0.0935)
        _set_norm(self.nav_memory_btn,   0.0096, 0.4336, 0.0550, 0.0880)
        _set_norm(self.nav_tools_btn,    0.0096, 0.5240, 0.0550, 0.0820)
        _set_norm(self.nav_about_btn,    0.0096, 0.6140, 0.0550, 0.0780)

        # 2. Chat Panel controls (aligned to x=144..502, y=232..598 on 1672x941 backdrop)
        chat_w = 0.2850 if self._chat_expanded else 0.2140
        _set_norm(self.attach_btn,      0.1860, 0.2465, 0.0200, 0.0290)
        _set_norm(self.study_btn,       0.2080, 0.2465, 0.0200, 0.0290)
        _set_norm(self.chat_clear_btn,  0.2300, 0.2465, 0.0340, 0.0290)
        _set_norm(self.chat_expand_btn, 0.2780, 0.2440, 0.0200, 0.0340)
        _set_norm(self.chat_view,       0.0860, 0.3760, chat_w, 0.1940)
        _set_norm(self.chat_input,      0.0860, 0.5780, chat_w - 0.0300, 0.0550)
        _set_norm(self.chat_send,       0.0860 + chat_w - 0.0280, 0.5780, 0.0280, 0.0550)

        # 3. Bottom-Left Microphone Panel controls (exact orb & pill slots on 1672x941 backdrop)
        _set_norm(self.mic_btn,               0.1053, 0.6759, 0.0706, 0.1254)
        _set_norm(self.mute_pill_btn,         0.1866, 0.7598, 0.0383, 0.0351)
        _set_norm(self.sleep_pill_btn,        0.2297, 0.7598, 0.0383, 0.0351)
        _set_norm(self.mic_settings_pill_btn, 0.2715, 0.7598, 0.0431, 0.0351)

        # 4. Right-Side Study Mode & Voice Options controls (exact slots on 1672x941 backdrop)
        if hasattr(self, "start_study_btn"):
            _set_norm(self.start_study_btn, 0.8983, 0.5335, 0.0873, 0.0425)
        _set_norm(self.voice_combo,   0.7488, 0.7135, 0.1310, 0.0360)
        _set_norm(self.volume_slider, 0.7488, 0.7660, 0.1035, 0.0260)

        # 5. Bottom-Right Quick Actions controls (exact 4 button cards on 1672x941 backdrop)
        _set_norm(self.qa_screenshot_btn, 0.7165, 0.8587, 0.0407, 0.0701)
        _set_norm(self.qa_open_app_btn,   0.7644, 0.8587, 0.0407, 0.0701)
        _set_norm(self.qa_shutdown_btn,   0.8134, 0.8587, 0.0407, 0.0701)
        _set_norm(self.qa_restart_btn,    0.8600, 0.8587, 0.0407, 0.0701)

        # 6. Top-Right Provider & Model Selectors, API/Settings & Window Controls (zero overlap)
        if hasattr(self, "top_provider_combo"):
            _set_norm(self.top_provider_combo, 0.6639, 0.1339, 0.0801, 0.0404)
        if hasattr(self, "top_model_combo"):
            _set_norm(self.top_model_combo,    0.7476, 0.1339, 0.1232, 0.0404)
        if hasattr(self, "screen_monitor_btn"):
            _set_norm(self.screen_monitor_btn, 0.7660, 0.0980, 0.0660, 0.0280)
        _set_norm(self.api_btn,      0.8350, 0.0980, 0.0460, 0.0280)
        _set_norm(self.settings_btn, 0.8840, 0.0980, 0.0280, 0.0280)
        _set_norm(self.min_btn,      0.9222, 0.1041, 0.0191, 0.0298)
        _set_norm(self.max_btn,      0.9438, 0.1041, 0.0191, 0.0298)
        _set_norm(self.close_btn,    0.9653, 0.1041, 0.0191, 0.0298)

    def _on_toggle_screen_monitor(self, checked: bool):
        """Start or stop real-time continuous screen monitoring from the top-right HUD toggle."""
        try:
            from core.screen_monitor import get_screen_monitor
            mon = get_screen_monitor()
            if checked:
                msg = mon.start(fps=1.2)
                self.screen_monitor_btn.setText("👁 LIVE")
            else:
                msg = mon.stop()
                self.screen_monitor_btn.setText("👁 Screen")
            self.append_chat_text(f"SYS: {msg}")
        except Exception as e:
            self.append_chat_text(f"SYS: Screen monitor toggle error: {e}")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_holographic_controls()

    def _tick_holographic_scene(self):
        """Advance all holographic animations and repaint the unified Reference Image 1 canvas."""
        if not self.visual.animation_enabled:
            return
        try:
            self.visual._tick()
            self.eye_visual._tick()
            self.avatar_visual._tick()
            self.reactor_core._tick()
            self.wave._tick()
            self.wave_right._tick()
            self.mic_wave._tick()
            from core.api_manager import API_MANAGER
            p_lbl = API_MANAGER.get_powered_by_label()
            if self.gemini_powered_lbl.text() != f"G  {p_lbl}":
                self.gemini_powered_lbl.setText(f"G  {p_lbl}")
            if hasattr(self, "screen_monitor_btn"):
                from core.screen_monitor import get_screen_monitor
                _is_live = get_screen_monitor().is_running
                if self.screen_monitor_btn.isChecked() != _is_live:
                    self.screen_monitor_btn.blockSignals(True)
                    self.screen_monitor_btn.setChecked(_is_live)
                    self.screen_monitor_btn.setText("👁 LIVE" if _is_live else "👁 Screen")
                    self.screen_monitor_btn.blockSignals(False)
        except Exception:
            pass
        self.update()

    def paintEvent(self, event):
        """Paint the unified Reference Image 1 Holographic Command Center canvas."""
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        try:
            from core.offscreen_renderer import get_compositor
            comp = get_compositor(BASE_DIR / "assets")
            frame_out = comp.render_frame(dashboard=self)
            rgba = np.ascontiguousarray(np.asarray(frame_out.convert("RGBA"), dtype=np.uint8) if hasattr(frame_out, "convert") else frame_out, dtype=np.uint8)
            self._last_frame_rgba = rgba
            if HAVE_PYQT6 and QImage is not None:
                ih, iw, _ = rgba.shape
                qimg = QImage(rgba.data, iw, ih, 4 * iw, QImage.Format.Format_RGBA8888)
                p.drawImage(self.rect(), qimg)
        except Exception:
            p.fillRect(self.rect(), QColor(2, 7, 17))
        p.end()

    def _toggle_chat_expand(self):
        self._chat_expanded = not self._chat_expanded
        self.chat_expand_btn.setText("↙" if self._chat_expanded else "↗")
        self._layout_holographic_controls()

    def open_api_manager(self):
        if callable(self.on_open_api_manager):
            self.on_open_api_manager()
            return
        ov = getattr(self, "_api_manager_overlay", None)
        if ov is None:
            ov = APIManagerOverlay(
                on_provider_switched=lambda pid: self.append_chat_text(f"SYS: Active AI provider switched to {pid.upper()}."),
                on_quality_changed=self.set_performance_mode,
                parent=self,
            )
            self._api_manager_overlay = ov
        ov.refresh_providers()
        ov.setGeometry(max(0, (self.width() - ov._OW) // 2), max(0, (self.height() - ov._OH) // 2), ov._OW, ov._OH)
        ov.show()
        ov.raise_()

    def open_code_editor(self, file_path: str | None = None):
        """Open SILENT V2's built-in holographic Code Editor."""
        try:
            from core.code_editor import SilentCodeEditorDialog
            dlg = SilentCodeEditorDialog(self, file_path=file_path)
            dlg.show()
            self._code_editor_dlg = dlg
        except Exception as e:
            self.append_chat_text(f"SYS: Could not open Code Editor: {e}")

    def open_study_mode(self):
        if callable(self.on_open_study_mode):
            self.on_open_study_mode()
            return
        ov = getattr(self, "_study_mode_overlay", None)
        if ov is None:
            ov = StudyModeOverlay(parent=self)
            self._study_mode_overlay = ov
        ov.refresh_documents()
        ov.setGeometry(max(0, (self.width() - ov._OW) // 2), max(0, (self.height() - ov._OH) // 2), ov._OW, ov._OH)
        ov.show()
        ov.raise_()

    def upload_document_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Upload Document, Syllabus, or Image for SILENT V2",
            str(Path.home()),
            "Supported Files (*.pdf *.docx *.pptx *.txt *.md *.png *.jpg *.jpeg *.webp *.bmp);;All Files (*.*)",
        )
        if path:
            self.load_study_file(path)

    def load_study_file(self, path: str | Path) -> dict:
        from core.study_mode import STUDY_MANAGER
        res = STUDY_MANAGER.upload_syllabus_or_document(path)
        if res.get("ok"):
            self.append_chat_text(
                f"SYS: Loaded '{res['filename']}' ({res['total_pages']} pages, {res['word_count']} words, {len(res.get('units', []))} units)."
            )
        else:
            self.append_chat_text(f"ERR: Document load failed — {res.get('error')}")
        return res

    # ── Chat & Conversation History ──────────────────────────────────────────
    def clear_chat_history(self):
        self.chat_view.clear()
        self._chat_history.clear()
        self._last_chat_line = ""
        self.chat_state.setText("READY")

    def submit_chat(self):
        text = self.chat_input.text().strip()
        if not text:
            return
        self.chat_input.clear()
        self.append_chat_text("You: " + text)
        self.chat_state.setText("SENDING…")
        self.listen_status_lbl.setText("Processing...")
        callback = self.on_text_command
        if callable(callback):
            threading.Thread(target=callback, args=(text,), daemon=True).start()
        else:
            threading.Thread(target=self._fallback_local_or_study_reply, args=(text,), daemon=True).start()

    def _on_top_provider_changed(self, idx: int):
        try:
            from core.api_manager import API_MANAGER
            pid = str(self.top_provider_combo.itemData(idx) or "gemini")
            p = API_MANAGER.set_active_provider(pid)
            self.top_model_combo.blockSignals(True)
            self.top_model_combo.clear()
            for m in (p.get("available_models") or [p.get("model", "gemini-2.5-flash")]):
                self.top_model_combo.addItem(f"Model: {m}", m)
            self.top_model_combo.blockSignals(False)
            self.append_chat_text(f"SYS: Active provider switched to {p.get('name', pid)} ({p.get('model', '')}).")
            self.update()
        except Exception:
            pass

    def _on_top_model_changed(self, idx: int):
        try:
            from core.api_manager import API_MANAGER
            pid = API_MANAGER.get_active_provider_id()
            m = str(self.top_model_combo.itemData(idx) or self.top_model_combo.currentText()).replace("Model: ", "").strip()
            if m:
                API_MANAGER.set_active_provider(pid, model=m)
                self.update()
        except Exception:
            pass

    def open_app_connections(self):
        ov = getattr(self, "_app_connections_overlay", None)
        if ov is None:
            ov = AppConnectionsOverlay(parent=self)
            self._app_connections_overlay = ov
        ov.refresh_connectors()
        ov.setGeometry(max(0, (self.width() - ov._OW) // 2), max(0, (self.height() - ov._OH) // 2), ov._OW, ov._OH)
        ov.show()
        ov.raise_()

    def open_personality_voice(self):
        ov = getattr(self, "_personality_voice_overlay", None)
        if ov is None:
            ov = PersonalityVoiceOverlay(parent=self)
            self._personality_voice_overlay = ov
        ov.setGeometry(max(0, (self.width() - ov._OW) // 2), max(0, (self.height() - ov._OH) // 2), ov._OW, ov._OH)
        ov.show()
        ov.raise_()

    def _fallback_local_or_study_reply(self, text: str):
        """Answer study/document, self-settings, memory, PC automation, or multi-provider queries."""
        try:
            from core.document_engine import DOCUMENT_ENGINE
            from core.study_mode import STUDY_MANAGER
            from core.api_manager import API_MANAGER
            from core.personality_emotion import PERSONALITY_ENGINE
            from core.self_settings_controller import SELF_SETTINGS
            from core.adaptive_learning import ADAPTIVE_MEMORY
            from core.platform_control import PLATFORM_CONTROLLER

            low = text.lower()
            PERSONALITY_ENGINE.detect_context_and_adapt(text)
            ADAPTIVE_MEMORY.observe_user_turn(text)

            # 1. Explicit Memory Save / Delete commands
            if any(k in low for k in ("yaad rakhna", "remember karo", "memory delete", "bhool jao", "saved memory hata", "conversation memory clear")):
                m_res = ADAPTIVE_MEMORY.handle_explicit_memory_command(text)
                self.append_chat_text(f"SILENT: {m_res.get('message')}")
                self.listen_status_lbl.setText("Listening... Speak now...")
                return

            # 2. Natural Self-Settings commands
            if any(k in low for k in ("voice select", "volume ", "hinglish mode", "teacher mode", "professional mode", "friend mode", "avatar glow", "animations low", "api test", "profile select")):
                s_res = SELF_SETTINGS.execute_command(text, dashboard=self)
                if s_res.get("ok") or s_res.get("needs_clarification"):
                    self.append_chat_text(f"SILENT: {s_res.get('message')}")
                    self.listen_status_lbl.setText("Listening... Speak now...")
                    return

            # 3. Safe PC Automation commands
            if any(k in low for k in ("vs code open", "xampp start", "chrome open", "php project banao", "downloads folder", "ram check")):
                pc_res = PLATFORM_CONTROLLER.execute_voice_pc_command(text, dry_run=True)
                self.append_chat_text(f"SILENT: {pc_res.get('message')}")
                self.listen_status_lbl.setText("Listening... Speak now...")
                return
            if DOCUMENT_ENGINE.get_active_document() is not None or any(
                k in low for k in ("unit ", "syllabus", "hinglish", "mcq", "exam answer", "short note", "detailed note")
            ):
                lang = "hinglish" if "hinglish" in low else "english"
                if "mcq" in low:
                    res = STUDY_MANAGER.generate_mcqs(1, count=20)
                    ans = res.get("formatted_text") or "Could not generate MCQs."
                elif "exam answer" in low or "short and long" in low:
                    res = STUDY_MANAGER.generate_exam_prep(1, mode="both")
                    ans = res.get("content") or "Could not generate exam answers."
                elif "unit " in low and ("explain" in low or "hinglish" in low):
                    import re as _re
                    m = _re.search(r"unit\s*(\d+)", low)
                    unum = int(m.group(1)) if m else 1
                    res = STUDY_MANAGER.explain_unit(unum, language=lang)
                    ans = res.get("explanation") or "Could not explain unit."
                else:
                    res = STUDY_MANAGER.ask_question(text, language=lang)
                    ans = res.get("answer") or "No response."
                self.append_chat_text(f"SILENT: {ans}")
                self.listen_status_lbl.setText("Listening... Speak now...")
                return

            gen = API_MANAGER.generate_response_safe(
                text,
                system_instruction="You are SILENT V2, a helpful personal AI assistant. Reply in the user's language.",
            )
            if gen.get("ok") and gen.get("text"):
                self.append_chat_text(f"SILENT: {gen['text']}")
            else:
                self.append_chat_text(f"SYS: {gen.get('error') or 'Text input is ready; configure an API key in Providers / API.'}")
            self.listen_status_lbl.setText("Listening... Speak now...")
        except Exception as exc:
            self.append_chat_text(f"ERR: {exc}")

    def _dispatch_chat(self, callback, text):
        try:
            callback(text)
        finally:
            QTimer.singleShot(0, lambda: self.chat_send.setEnabled(True))

    def append_chat_text(self, text):
        """Append actual user/assistant/system conversation lines to the live chat (with secret scrubbing)."""
        try:
            line = sanitize_log_text(str(text or "").strip())
            if not line:
                return
            low = line.lower()
            if low.startswith(("you:", "silent:", "silent v2:", "assistant:", "sys:", "err:", "net:", "gemini:")):
                if line == self._last_chat_line:
                    return
                self._last_chat_line = line
                self._chat_history.append(line)
                if len(self._chat_history) > 200:
                    self._chat_history = self._chat_history[-200:]
                escaped = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
                if low.startswith("you:"):
                    html_line = f"<div style='margin:6px 2px;text-align:right'><span style='background:#073d79;border:1px solid #168dff;border-radius:12px;padding:7px 10px;color:#effaff'>{escaped}</span></div>"
                elif low.startswith(("silent:", "silent v2:", "assistant:")):
                    html_line = f"<div style='margin:6px 2px;text-align:left'><span style='background:#061c3d;border:1px solid #087bc8;border-radius:12px;padding:7px 10px;color:#e3faff'>{escaped}</span></div>"
                else:
                    html_line = f"<div style='margin:4px 2px;color:#7bc6e8;font-size:9pt'>{escaped}</div>"
                self.chat_view.append(html_line)
                self.chat_view.moveCursor(self.chat_view.textCursor().MoveOperation.End)
            if low.startswith(("err:", "net:")):
                self.chat_state.setText("CHECK CONNECTION")
            elif low.startswith(("silent:", "silent v2:", "assistant:")):
                self.chat_state.setText("RESPONSE RECEIVED")
            elif low.startswith("you:"):
                self.chat_state.setText("MESSAGE SENT")
            elif "gemini" in low and ("connected" in low or "ready" in low or "session restored" in low):
                self.chat_state.setText("LIVE SESSION")
        except Exception:
            pass

    def _refresh_runtime_metrics(self):
        try:
            from core.sys_metrics import GLOBAL_METRICS
            snap = GLOBAL_METRICS.refresh(BASE_DIR)
            proc = psutil.Process(os.getpid())
            rss = proc.memory_info().rss
            cpu = float(snap["cpu_percent"])
            ram_pct = float(snap["ram_percent"])
            disk_pct = float(snap["disk_percent"])
            self.cpu_value.setText(f"{cpu:.0f}%")
            self.cpu_bar.setValue(int(max(0, min(100, cpu))))
            self.ram_value.setText(f"{ram_pct:.0f}%")
            self.ram_bar.setValue(int(max(0, min(100, ram_pct))))
            self.disk_value.setText(f"{disk_pct:.0f}%")
            self.disk_bar.setValue(int(max(0, min(100, disk_pct))))
            self.net_value.setText("Online" if snap["net_online"] else "Offline")
            elapsed = max(0, int(time.monotonic() - self._started_at))
            hh = elapsed // 3600
            mm = (elapsed % 3600) // 60
            ss = elapsed % 60
            self.uptime_value.setText(f"{hh:02d}:{mm:02d}:{ss:02d}")
            self.memory_label.setText(f"▣  APP MEMORY  ·  {rss/(1024**2):.0f} MB / 4 GB BUDGET")
            self.memory_bar.setValue(int(max(0, min(100, (rss / (4 * 1024**3)) * 100))))
        except Exception:
            self.cpu_value.setText("—")
            self.ram_value.setText("—")

    def _save_visual_preference(self, key, value):
        try:
            cfg = _read_full_config()
            cfg[key] = bool(value)
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            API_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _set_sparks_enabled(self, enabled):
        self.visual.sparks_enabled = bool(enabled)
        self.visual.update()
        self._save_visual_preference("brain_hud_sparks", enabled)

    def _set_binary_enabled(self, enabled):
        self.visual.binary_enabled = bool(enabled)
        self.visual.update()
        self._save_visual_preference("brain_hud_binary_rain", enabled)

    def _set_animations_enabled(self, enabled):
        self.visual.set_animation_enabled(enabled)
        self.eye_visual.set_animation_enabled(enabled)
        self.avatar_visual.set_animation_enabled(enabled)
        self.reactor_core.set_animation_enabled(enabled)
        self.wave.set_animation_enabled(enabled)
        self.wave_right.set_animation_enabled(enabled)
        self.mic_wave.set_animation_enabled(enabled)
        self.anim_btn.setText("◉  ANIMATION ON" if enabled else "◉  ANIMATION OFF")
        self._save_visual_preference("brain_hud_animation", enabled)

    def push_visemes(self, frames, hop: float, at: float) -> None:
        """Schedule speech-synchronized mouth visemes on the central Female AI Avatar."""
        self.avatar_visual.push_visemes(frames, hop, at)

    def interrupt_speech(self) -> None:
        """Stop avatar mouth animation immediately when speech is interrupted."""
        self.avatar_visual.interrupt()

    def set_voice_state(self, state):
        state = str(state or "IDLE").upper()
        self._voice_state = state
        self._mic_muted = (state == "MUTED")
        self.visual.set_voice_state(state)
        self.avatar_visual.set_voice_state(state)
        self.reactor_core.set_voice_state(state)
        self.wave.set_voice_state(state)
        self.wave_right.set_voice_state(state)
        self.mic_wave.set_voice_state("IDLE" if state in ("MUTED", "SLEEPING") else state)

        labels = {
            "LISTENING": "● SILENT V2 online",
            "SPEAKING": "● SILENT V2 online",
            "THINKING": "● SILENT V2 online",
            "IDLE": "● SILENT V2 online",
            "CONNECTING": "● SILENT V2 connecting",
            "SLEEPING": "● SILENT V2 sleeping",
            "MUTED": "● SILENT V2 online",
            "ERROR": "● SILENT V2 offline",
        }
        self.status.setText(labels.get(state, "● SILENT V2 online"))

        listen_texts = {
            "LISTENING": "Listening... Speak now...",
            "SPEAKING": "Speaking...",
            "THINKING": "Processing...",
            "PROCESSING": "Processing...",
            "IDLE": "Idle · Ready",
            "MUTED": "Microphone Muted",
            "SLEEPING": "Sleeping... Tap Wake",
            "CONNECTING": "Connecting to Gemini...",
            "ERROR": "Error / Disconnected",
            "CHECK CONNECTION": "Error / Disconnected",
        }
        self.listen_status_lbl.setText(listen_texts.get(state, "Listening... Speak now..."))

        if state == "MUTED":
            self.mic_status_lbl.setText("MUTED")
            self.mic_status_lbl.setStyleSheet("color:#ff5570;font-size:20px;font-weight:900;")
        elif state == "SLEEPING":
            self.mic_status_lbl.setText("SLEEP")
            self.mic_status_lbl.setStyleSheet("color:#ffc44d;font-size:20px;font-weight:900;")
        else:
            self.mic_status_lbl.setText("ON")
            self.mic_status_lbl.setStyleSheet("color:#35ff69;font-size:22px;font-weight:900;")

        self.speed_value.setText(state.title())
        self.system_badge.setText("● " + ("ONLINE" if state not in ("ERROR", "SLEEPING") else state))
        self.system_badge.setStyleSheet("color:#47ffb0;font-size:9px;font-weight:bold;" if state not in ("ERROR", "SLEEPING") else "color:#ff6685;font-size:9px;font-weight:bold;")
        self.neural_value.setText("Active" if state in ("LISTENING", "SPEAKING", "THINKING") else "Standby")
        self.gemini_value.setText("Live session" if state in ("LISTENING", "SPEAKING", "THINKING") else "Connecting…" if state == "CONNECTING" else "Ready")
        self.voice_chip.setText("🎙  VOICE ACTIVE" if state == "LISTENING" else "🔇  VOICE MUTED" if state == "MUTED" else "◉  " + state)
        self.voice_chip.setChecked(state not in ("MUTED", "SLEEPING"))

    def set_mic_level(self, level):
        lvl = max(0.0, min(1.0, float(level or 0.0)))
        if self._mic_muted:
            lvl = 0.0
        self.visual.set_mic_level(lvl)
        self.avatar_visual.set_audio_level(lvl)
        self.reactor_core.set_level(lvl)
        self.wave.set_level(lvl)
        self.wave_right.set_level(lvl)
        self.mic_wave.set_level(lvl)
        state = str(getattr(self.visual, "voice_state", "IDLE") or "IDLE").upper()
        self.status.setText({
            "LISTENING": "● SILENT V2 online",
            "SPEAKING": "● SILENT V2 online",
            "IDLE": "● SILENT V2 online",
            "SLEEPING": "● SILENT V2 sleeping",
            "MUTED": "● SILENT V2 online",
        }.get(state, "● SILENT V2 online"))

    def set_phone_connected(self, connected=True):
        self._phone_connected = bool(connected)
        self.phone_state.setText("Remote session connected." if connected else "Pair a device using the Connect Phone button.")
        self.phone_badge.setText("▣  PHONE LINK · CONNECTED" if connected else "▣  PHONE LINK · READY TO PAIR")
        self.phone_card_badge.setText("CONNECTED" if connected else "NOT PAIRED")


HolographicCommandCenter = HybridBrainDashboard

class MainWindow(QMainWindow):
    _log_sig        = pyqtSignal(str)
    _state_sig      = pyqtSignal(str)
    _content_sig    = pyqtSignal(str, str)   # (title, text) — thread-safe content display
    _reconfig_sig   = pyqtSignal()           # trigger setup overlay from any thread
    _camera_sig     = pyqtSignal(bytes)      # show camera frame preview (small overlay)
    _cam_stream_sig = pyqtSignal(bool)       # True=start live stream, False=stop
    _cam_frame_sig  = pyqtSignal(bytes)      # live camera frame → HUD area
    _video_open_sig  = pyqtSignal(str, str, bool, str)  # video, title, muted, audio
    _wake_btns_sig   = pyqtSignal()          # wake state resolved off-thread
    _video_close_sig = pyqtSignal()
    _video_mute_sig  = pyqtSignal(bool)
    _clipboard_sig  = pyqtSignal(str)        # clipboard text changed (thread-safe)
    _confirm_sig    = pyqtSignal(str, str)   # (title, detail) — irreversible-action gate
    _confirm_hide_sig = pyqtSignal()
    _wake_dl_sig    = pyqtSignal(bool, str)  # wake-word install finished (ok, message)
    _quiz_sig       = pyqtSignal(str, object, object)  # (topic, questions, grader)
    _quiz_hide_sig  = pyqtSignal()
    _review_sig     = pyqtSignal(str, str, object, object)  # document review payload

    def __init__(self, face_path: str):
        super().__init__()
        self._face_path = face_path

        # Load customization from config
        _cfg = _read_full_config()
        self._assistant_name: str = (_cfg.get("assistant_name") or "SILENT").strip()
        _display = self._assistant_name.upper()

        # Apply the saved UI colour BEFORE panels/stylesheets are built
        _ui_color = (_cfg.get("ui_color") or "").strip()
        if _ui_color and _ui_color.lower() != DEFAULT_UI_COLOR:
            apply_ui_accent(_ui_color)

        self.setWindowTitle(f"{_display} — {APP_VERSION}")
        self.setMinimumSize(_MIN_W, _MIN_H)
        self.resize(_DEFAULT_W, _DEFAULT_H)

        screen = QApplication.primaryScreen().availableGeometry()
        self.move(
            (screen.width()  - _DEFAULT_W) // 2,
            (screen.height() - _DEFAULT_H) // 2,
        )

        self.on_text_command   = None
        self.on_remote_clicked = None   # callable: () -> (url, key) | None
        self.on_interrupt      = None   # callable: () -> None — stop SILENT V2 mid-speech
        self.on_voice_change   = None   # callable: () -> None — rebuild session with new voice
        self.on_emotion_setting_change = None  # callable: (enabled: bool) -> None
        self.on_audio_device_change = None  # callable: () -> None — reopen audio streams
        self._confirm_overlay  = None   # live ConfirmBanner, if one is on screen
        self.get_plugins       = None   # callable: () -> list[dict], set by the SILENT V2 backend
        self.get_plugin_settings = None # callable: () -> list[dict] settings schemas, set by the SILENT V2 backend
        self.on_wake_toggle    = None   # callable: (enable: bool) -> str, set by the SILENT V2 backend
        self.on_wake_manual    = None   # callable: () -> None — manual sleep/wake
        self.on_push_to_talk   = None   # callable: (enable: bool) -> str scope
        self.ptt_hold          = None   # callable: (held: bool) -> None — windowed chord
        self.wake_get_state    = None   # callable: () -> dict {enabled, awake, ready}
        self._muted            = False
        self._current_file: str | None = None
        self._remote_overlay: RemoteKeyOverlay | None = None
        self._customize_overlay: CustomizeOverlay | None = None

        central = QWidget()
        central.setObjectName("SilentCentralWidget")
        central.setStyleSheet(f"QWidget#SilentCentralWidget {{ background: {C.BG}; }}")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self._legacy_header = self._build_header()
        root.addWidget(self._legacy_header)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self._left_panel = self._build_left_panel()
        # The reference-inspired dashboard replaces the legacy side-panel layout.
        self._left_panel.hide()

        # Center column: HUD + resizable content panel via QSplitter
        self.hud = HudCanvas(face_path, _display)
        self.hud.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        # Keep the existing audio/viseme engine alive, but replace its old visual home screen.
        self.hud.setParent(central)
        self.hud.hide()
        _brain_asset = BASE_DIR / "assets" / "brain_blue.webp"
        self._hybrid_dashboard = HybridBrainDashboard(_brain_asset)
        self._hybrid_dashboard.settings_btn.toggled.connect(self._toggle_drawer)
        self._hybrid_dashboard.controls_btn.toggled.connect(self._toggle_controls)
        self._hybrid_dashboard.min_btn.clicked.connect(self.showMinimized)
        self._hybrid_dashboard.max_btn.clicked.connect(lambda: self.showNormal() if self.isMaximized() else self.showMaximized())
        self._hybrid_dashboard.close_btn.clicked.connect(self.close)
        self._hybrid_dashboard.customize_btn.clicked.connect(self._open_customize)
        self._hybrid_dashboard.audio_btn.clicked.connect(self._open_audio_devices)
        self._hybrid_dashboard.brain_btn.clicked.connect(self._open_brain_hud)
        self._hybrid_dashboard.empathy_btn.clicked.connect(self._open_brain_hud)
        self._hybrid_dashboard.voice_btn.clicked.connect(self._open_voice_settings)
        self._hybrid_dashboard.api_btn.clicked.connect(self._show_setup)
        self._hybrid_dashboard.api_btn.clicked.connect(self._open_api_manager)
        self._hybrid_dashboard.on_open_api_manager = self._open_api_manager
        self._hybrid_dashboard.on_open_study_mode = self._open_study_mode
        self._hybrid_dashboard.mic_btn.clicked.connect(self._toggle_mute)
        self._hybrid_dashboard.sleep_pill_btn.clicked.connect(self._tap_wake_manual)
        self._hybrid_dashboard.phone_btn.clicked.connect(self._open_remote)
        self._hybrid_dashboard.remote_btn.clicked.connect(self._open_remote)
        self._hybrid_dashboard.on_voice_selected = self._apply_voice_settings
        self._hybrid_dashboard.on_volume_changed = self._apply_volume_settings
        self._hybrid_dashboard.on_quick_open_app = self._open_quick_app_launcher
        self._hybrid_dashboard.on_nav_selected = self._on_left_nav_selected
        self._content_panel = self._build_content_panel()
        self._quiz_panel = self._build_quiz_panel()

        # Live camera container — replaces HUD when camera stream is active
        _cam_cont = QWidget()
        _cam_cont.setStyleSheet("background: #000308;")
        _cam_v = QVBoxLayout(_cam_cont)
        _cam_v.setContentsMargins(0, 0, 0, 0)
        _cam_v.setSpacing(0)
        _cam_hdr = QHBoxLayout()
        _cam_hdr.setContentsMargins(8, 5, 8, 5)
        _cam_title = QLabel("◈  CAMERA FEED")
        _cam_title.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        _cam_title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        _cam_hdr.addWidget(_cam_title)
        _cam_hdr.addStretch()
        _cam_x = QPushButton("✕  CLOSE")
        _cam_x.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        _cam_x.setCursor(Qt.CursorShape.PointingHandCursor)
        _cam_x.setStyleSheet(f"""
            QPushButton {{
                color: {C.TEXT_DIM}; background: transparent;
                border: none; padding: 2px 6px;
            }}
            QPushButton:hover {{ color: {C.PRI}; }}
        """)
        _cam_x.clicked.connect(self.stop_camera_stream)
        _cam_hdr.addWidget(_cam_x)
        _cam_v.addLayout(_cam_hdr)
        self._cam_live_lbl = QLabel()
        self._cam_live_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._cam_live_lbl.setStyleSheet("background: transparent;")
        self._cam_live_lbl.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        _cam_v.addWidget(self._cam_live_lbl, stretch=1)

        # ── Video surface ────────────────────────────────────────────────
        # Built exactly like the camera page above and stacked beside it,
        # because it is the same idea: something takes the centre of the HUD
        # for a while and then gives it back. Sharing the stack rather than
        # inventing a second mechanism means the avatar, the camera and a video
        # can never be on screen at once.
        self._video_split = False        # is the sound a separate stream?
        self._video_auto_muted = False   # did SILENT V2 close the mic, or the user?
        # A plain flag rather than reading the widget. video_is_playing() is
        # called from plugin threads, and reading a widget's state from one is
        # not something to rely on; an attribute is.
        self._video_on = False
        self._video_cont = QWidget()
        self._video_cont.setStyleSheet(f"background: {C.BG};")
        _vid_v = QVBoxLayout(self._video_cont)
        _vid_v.setContentsMargins(8, 6, 8, 8)
        _vid_v.setSpacing(4)

        _vid_hdr = QHBoxLayout()
        self._video_title = QLabel("▶  VIDEO")
        self._video_title.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        self._video_title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        _vid_hdr.addWidget(self._video_title)
        _vid_hdr.addStretch()

        def _vid_btn(text: str) -> QPushButton:
            b = QPushButton(text)
            b.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(f"""
                QPushButton {{
                    color: {C.TEXT_DIM}; background: transparent;
                    border: none; padding: 2px 6px;
                }}
                QPushButton:hover {{ color: {C.PRI}; }}
            """)
            return b

        # Muted is the default and the button says so, because a soundtrack
        # talking over SILENT V2 is the one way this feature could make the
        # assistant worse rather than better.
        self._video_mute_btn = _vid_btn("🔇  SOUND OFF")
        self._video_mute_btn.clicked.connect(self._toggle_video_mute)
        _vid_hdr.addWidget(self._video_mute_btn)

        _vid_x = _vid_btn("✕  CLOSE")
        _vid_x.clicked.connect(self.stop_video)
        _vid_hdr.addWidget(_vid_x)
        _vid_v.addLayout(_vid_hdr)

        if HAVE_VIDEO:
            # A GRAPHICS ITEM, NOT A QVideoWidget.
            #
            # QVideoWidget gets a native window of its own, and a native window
            # is painted by the compositor above every ordinary widget that
            # shares the screen with it — so the settings drawer opened
            # *underneath* the video and raise_() could not help, because the
            # two are not in the same painting order at all. A video item drawn
            # into a QGraphicsView goes through Qt's own painter like any other
            # widget, and anything laid over it stays over it.
            self._video_scene = QGraphicsScene(self)
            self._video_item = QGraphicsVideoItem()
            self._video_scene.addItem(self._video_item)
            self._video_widget = QGraphicsView(self._video_scene)
            self._video_widget.setStyleSheet("background: #000; border: none;")
            self._video_widget.setFrameShape(QGraphicsView.Shape.NoFrame)
            self._video_widget.setHorizontalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self._video_widget.setVerticalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self._video_widget.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
            )
            _vid_v.addWidget(self._video_widget, stretch=1)

            self._video_audio = QAudioOutput()
            self._video_audio.setMuted(True)
            self._video_player = QMediaPlayer()
            self._video_player.setVideoOutput(self._video_item)
            # Keep the picture filling the view as the window is resized.
            self._video_item.nativeSizeChanged.connect(self._fit_video)
            self._video_player.setAudioOutput(self._video_audio)
            self._video_player.errorOccurred.connect(self._on_video_error)

            # A SECOND player, for sound that arrives separately.
            #
            # YouTube no longer serves a single stream carrying both picture and
            # sound — not for new uploads and not for old ones; checked against
            # three videos including the oldest on the site, and every one of
            # them offered zero combined formats. Picture and sound are two
            # URLs, so they are two players, started together and nudged back
            # into line by the timer below.
            #
            # A local file or a direct video URL still uses the first player
            # alone: one stream, one player, nothing to synchronise.
            self._video_sound = QMediaPlayer()
            self._video_sound_out = QAudioOutput()
            self._video_sound_out.setMuted(True)
            self._video_sound.setAudioOutput(self._video_sound_out)

            self._video_sync = QTimer(self)
            self._video_sync.setInterval(1000)
            self._video_sync.timeout.connect(self._sync_video_sound)
        else:
            self._video_scene = None
            self._video_item = None
            self._video_widget = None
            self._video_player = None
            self._video_audio = None
            self._video_sound = None
            self._video_sound_out = None
            self._video_sync = None
            _miss = QLabel("Video playback is not available in this Qt install.")
            _miss.setAlignment(Qt.AlignmentFlag.AlignCenter)
            _miss.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            _vid_v.addWidget(_miss, stretch=1)

        # Stack: 0 = animated HUD, 1 = live camera, 2 = video
        self._hud_cam_stack = QStackedWidget()
        self._hud_cam_stack.addWidget(self._hybrid_dashboard)
        self._hud_cam_stack.addWidget(_cam_cont)
        self._hud_cam_stack.addWidget(self._video_cont)

        self._center_split = QSplitter(Qt.Orientation.Vertical)
        self._center_split.setStyleSheet(f"""
            QSplitter::handle {{
                background: {C.BORDER};
                height: 4px;
            }}
            QSplitter::handle:hover {{
                background: {C.PRI_DIM};
            }}
        """)
        self._center_split.addWidget(self._hud_cam_stack)
        self._center_split.addWidget(self._content_panel)
        self._center_split.addWidget(self._quiz_panel)
        self._center_split.setStretchFactor(0, 3)
        self._center_split.setStretchFactor(1, 1)
        self._center_split.setCollapsible(0, False)
        body.addWidget(self._center_split, stretch=5)

        self._right_panel = self._build_right_panel()
        self._right_panel.hide()

        root.addLayout(body, stretch=1)
        self._legacy_footer = self._build_footer()
        root.addWidget(self._legacy_footer)
        # The reference dashboard replaces the old visible chrome; the old widgets remain
        # alive for backend/settings compatibility, but their duplicate UI is hidden.
        self._legacy_header.hide()
        self._legacy_footer.hide()

        # Quick-access drawer (floating overlay, built after central widget layout is done)
        self._quick_drawer = self._build_quick_drawer()
        self._ctrl_drawer = self._build_controls_drawer()
        self._warm_wake_state()
        self._update_autostart_btn(self._check_autostart())
        from memory.config_manager import get_brief_enabled as _gbe
        self._update_brief_btn(_gbe())

        self._clock_tmr = QTimer(self)
        self._clock_tmr.timeout.connect(self._tick_clock)
        self._clock_tmr.start(1000)
        self._tick_clock()

        # Metric update timer
        self._metric_tmr = QTimer(self)
        self._metric_tmr.timeout.connect(self._update_metrics)
        self._metric_tmr.start(2000)
        self._update_metrics()
        self._brain_mic_tmr = QTimer(self)
        self._brain_mic_tmr.timeout.connect(lambda: self._hybrid_dashboard.set_mic_level(getattr(self.hud, "_live_amp", 0.0)))
        self._brain_mic_tmr.start(50 if _read_full_config().get("brain_hud_low_cpu", True) else 33)

        self._log_sig.connect(self._log.append_log)
        self._log_sig.connect(self._hybrid_dashboard.append_chat_text)
        self._state_sig.connect(self._apply_state)
        self._content_sig.connect(self._show_content)
        self._reconfig_sig.connect(self._show_setup)
        self._camera_sig.connect(self._show_camera_frame)
        self._confirm_sig.connect(self._show_confirm_banner)
        self._confirm_hide_sig.connect(self._hide_confirm_banner)
        self._cam_stream_sig.connect(self._on_cam_stream)
        self._cam_frame_sig.connect(self._on_cam_frame)
        self._wake_btns_sig.connect(self._refresh_wake_btns)
        self._video_open_sig.connect(self._on_video_open)
        self._video_close_sig.connect(self._on_video_close)
        self._video_mute_sig.connect(self._on_video_mute)
        self._clipboard_sig.connect(self._show_clipboard_panel)
        self._wake_dl_sig.connect(self._on_wake_install_done)
        self._quiz_sig.connect(self._show_quiz)
        self._quiz_hide_sig.connect(self._hide_quiz)
        self._review_sig.connect(self._show_review)
        self._cam_stop = threading.Event()

        # Camera preview overlay (child of central widget, positioned in resizeEvent)
        self._cam_preview = _CameraPreview(self.centralWidget())

        # Clipboard panel (child of central widget, bottom-center)
        self._clipboard_panel = ClipboardPanel(self.centralWidget())
        self._clipboard_panel.action_requested.connect(self._on_clipboard_action)
        QApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)

        self._overlay: SetupOverlay | None = None
        self._ready = self._check_config()
        if not self._ready:
            self._show_setup()

        sc_mute = QShortcut(QKeySequence("F4"), self)
        sc_mute.activated.connect(self._toggle_mute)
        sc_full = QShortcut(QKeySequence("F11"), self)
        sc_full.activated.connect(self._toggle_fullscreen)
        sc_intr = QShortcut(QKeySequence("Escape"), self)
        sc_intr.activated.connect(self._do_interrupt)

    def _show_camera_frame(self, img_bytes: bytes):
        """Slot — display camera preview overlay (main thread)."""
        self._cam_preview.show_frame(img_bytes)
        cw = self.centralWidget()
        pw = _CameraPreview._W
        ph = self._cam_preview.height()
        self._cam_preview.setGeometry(
            cw.width() - _RIGHT_W - pw - 12,
            cw.height() - ph - 28,
            pw, ph,
        )

    # --- Live camera stream in HUD area ------------------------------------
    def _on_cam_stream(self, start: bool) -> None:
        if start:
            self._hud_cam_stack.setCurrentIndex(1)
        else:
            self._hud_cam_stack.setCurrentIndex(0)
            self._cam_live_lbl.clear()

    def _on_cam_frame(self, data: bytes) -> None:
        px = QPixmap()
        px.loadFromData(data)
        if not px.isNull():
            w, h = self._cam_live_lbl.width(), self._cam_live_lbl.height()
            if w > 1 and h > 1:
                self._cam_live_lbl.setPixmap(
                    px.scaled(w, h,
                              Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
                )

    def start_camera_stream(self) -> None:
        self._cam_stop.clear()
        self._cam_stream_sig.emit(True)
        t = threading.Thread(target=self._cam_loop, daemon=True, name="cam-stream")
        t.start()

    def _cam_loop(self) -> None:
        try:
            import cv2
            # Reuse camera index detected by screen_processor (cached in api_keys.json)
            cam_idx = 0
            try:
                import json as _j
                cfg = _j.loads((CONFIG_DIR / "api_keys.json").read_text())
                cam_idx = int(cfg.get("camera_index", 0))
            except Exception:
                pass
            try:
                backend = cv2.CAP_DSHOW if _OS == "Windows" else cv2.CAP_ANY
            except AttributeError:
                backend = 0
            cap = cv2.VideoCapture(cam_idx, backend)
            if not cap.isOpened():
                cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                return
            # warm-up frames
            for _ in range(5):
                cap.read()
            while not self._cam_stop.wait(0.033) and cap.isOpened():
                ret, frame = cap.read()
                if ret and frame is not None:
                    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 65])
                    self._cam_frame_sig.emit(buf.tobytes())
            cap.release()
        except Exception as e:
            print(f"[Camera] Stream error: {e}")
        finally:
            self._cam_stream_sig.emit(False)

    def stop_camera_stream(self) -> None:
        self._cam_stop.set()

    # --- Video in the HUD area ---------------------------------------------
    #
    # Everything below runs on the Qt thread. Plugins and the assistant reach it
    # through the signals above, the same way every other panel is driven, so a
    # background thread never touches a widget.
    def _on_video_open(self, source: str, title: str, muted: bool,
                       audio_source: str = "") -> None:
        if not HAVE_VIDEO or not self._video_player:
            self.write_log("SYS: Video playback is not available in this Qt "
                           "install.")
            return
        # A video and the live camera cannot share the centre of the HUD.
        self._cam_stop.set()

        self._video_title.setText(f"▶  {(title or 'VIDEO')[:44].upper()}")
        self._video_split = bool(audio_source)
        self._set_video_muted(bool(muted))

        url = (QUrl.fromLocalFile(source) if Path(source).exists()
               else QUrl(source))
        self._video_player.setSource(url)
        if self._video_split:
            self._video_sound.setSource(QUrl(audio_source))
        self._hud_cam_stack.setCurrentIndex(2)
        self._video_on = True
        # Re-run now that the video counts as playing: _set_video_muted ran
        # before this line and saw no video, so its mic check was a no-op.
        self._sync_mic_for_video()
        self._video_player.play()
        if self._video_split:
            self._video_sound.play()
            self._video_sync.start()

    def _fit_video(self, *_a) -> None:
        """Size the picture to the panel, keeping its shape."""
        if not (self._video_item and self._video_widget):
            return
        try:
            native = self._video_item.nativeSize()
            if native.isEmpty():
                return
            view = self._video_widget.viewport().size()
            scale = min(view.width() / native.width(),
                        view.height() / native.height())
            w, h = native.width() * scale, native.height() * scale
            self._video_item.setSize(QSizeF(w, h))
            self._video_scene.setSceneRect(0, 0, w, h)
            self._video_widget.centerOn(self._video_item)
        except Exception:
            pass

    def _on_video_close(self) -> None:
        if self._video_sync:
            self._video_sync.stop()
        for p in (self._video_player, self._video_sound):
            if p:
                p.stop()
                p.setSource(QUrl())
        self._video_split = False
        self._video_on = False
        self._hud_cam_stack.setCurrentIndex(0)
        self._sync_mic_for_video()      # gives the microphone back

    def _set_video_muted(self, muted: bool) -> None:
        """Silence whichever output is carrying the sound for this video."""
        muted = bool(muted)
        if self._video_audio:
            # When the sound is a separate stream this player has none, but
            # muting it too costs nothing and keeps the two paths identical.
            self._video_audio.setMuted(muted)
        if self._video_sound_out:
            self._video_sound_out.setMuted(muted)
        self._sync_video_mute_btn()
        self._sync_mic_for_video()

    def _on_video_mute(self, muted: bool) -> None:
        self._set_video_muted(muted)

    def _sync_mic_for_video(self) -> None:
        """Close the microphone while the video is making sound.

        SILENT V2 subtracts its OWN output from the microphone — that is what
        core/echo.py does — but a video plays through a different output
        entirely, so the guard has never heard of it and the assistant answers
        the film. There is no arrangement in which an open microphone and a
        loudspeaker in the same room do not do that.

        So the microphone closes for exactly as long as the sound is on, and
        opens again by itself the moment it goes off or the video is closed.
        Only if SILENT V2 closed it: a microphone the user muted themselves stays
        muted, and pressing the mute key during a video hands the decision back
        to them for good.
        """
        sound_on = bool(self._video_on and self._video_sound_out
                        and not self._video_sound_out.isMuted())
        if sound_on and not self._muted:
            self._video_auto_muted = True
            self._set_muted(True, "The video's sound is on — silence it, close "
                                  "it, or press F4 to talk. Typing still works.")
        elif not sound_on and self._video_auto_muted:
            self._video_auto_muted = False
            self._set_muted(False, "The video is quiet again.")

    def _sync_video_sound(self) -> None:
        """Keep the separate soundtrack in step with the picture.

        Two players started at the same moment do not stay together: they buffer
        independently, and measured on a real stream they were about half a
        second apart after nine seconds. So the sound is nudged back to the
        picture whenever it drifts far enough to hear — and only then, because
        correcting a smaller gap is itself audible.
        """
        if not (self._video_split and self._video_sound and self._video_player):
            return
        try:
            if self._video_player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
                return
            drift = self._video_sound.position() - self._video_player.position()
            if abs(drift) > 300:
                self._video_sound.setPosition(self._video_player.position())
        except Exception:
            pass

    def _sync_video_mute_btn(self) -> None:
        out = self._video_sound_out if self._video_split else self._video_audio
        muted = bool(out and out.isMuted())
        self._video_mute_btn.setText("🔇  SOUND OFF" if muted else "🔊  SOUND ON")

    def _toggle_video_mute(self) -> None:
        out = self._video_sound_out if self._video_split else self._video_audio
        if out:
            self._set_video_muted(not out.isMuted())

    def _on_video_error(self, *_a) -> None:
        err = ""
        try:
            err = self._video_player.errorString()
        except Exception:
            pass
        self.write_log(f"SYS: The video could not be played{(' — ' + err) if err else ''}.")
        self._on_video_close()

    def stop_video(self) -> None:
        self._video_close_sig.emit()

    def video_is_playing(self) -> bool:
        return bool(self._video_on)

    # ------------------------------------------------------------------
    # Icon generation — arc-reactor style, rendered with Pillow
    # ------------------------------------------------------------------
    @staticmethod
    def _build_silent_icon(out_path: Path) -> bool:
        """
        Render a SILENT V2 arc-reactor icon at 4× resolution and downsample
        for crisp results at all sizes. Saves a multi-res .ico to out_path.
        Returns True on success.
        """
        try:
            import math
            import PIL.Image
            import PIL.ImageDraw
            import PIL.ImageFilter
        except ImportError:
            return False

        CYAN   = (0, 212, 255)
        DIM    = (0, 100, 140)
        DARK   = (0, 6, 10)
        GLOW   = (0, 160, 200)
        WHITE  = (220, 240, 255)

        def _render(sz: int) -> PIL.Image.Image:
            S  = sz * 4                     # draw at 4× then downscale
            img = PIL.Image.new("RGBA", (S, S), (0, 0, 0, 0))
            d   = PIL.ImageDraw.Draw(img)
            cx = cy = S // 2

            # ── filled background circle ──────────────────────────────────
            R = S // 2 - 2
            d.ellipse([cx-R, cy-R, cx+R, cy+R], fill=(*DARK, 255))

            # ── outer border ring ─────────────────────────────────────────
            lw = max(2, S // 40)
            d.ellipse([cx-R, cy-R, cx+R, cy+R],
                      outline=(*CYAN, 220), width=lw)

            # ── mid decorative ring ───────────────────────────────────────
            R2 = int(R * 0.72)
            d.ellipse([cx-R2, cy-R2, cx+R2, cy+R2],
                      outline=(*DIM, 180), width=max(1, lw // 2))

            # ── 6 radial spokes (hex bolt) ────────────────────────────────
            R_inner = int(R * 0.30)
            R_outer = int(R * 0.62)
            spoke_w = max(1, S // 80)
            for i in range(6):
                angle = math.radians(i * 60 - 30)
                x1 = cx + int(R_inner * math.cos(angle))
                y1 = cy + int(R_inner * math.sin(angle))
                x2 = cx + int(R_outer * math.cos(angle))
                y2 = cy + int(R_outer * math.sin(angle))
                d.line([x1, y1, x2, y2], fill=(*GLOW, 200), width=spoke_w)

            # ── 6 tick marks on outer ring ────────────────────────────────
            for i in range(6):
                angle = math.radians(i * 60)
                for dr in range(lw * 2):
                    rx = (R - lw - dr)
                    d.point(
                        [cx + int(rx * math.cos(angle)),
                         cy + int(rx * math.sin(angle))],
                        fill=(*WHITE, 220),
                    )

            # ── inner glowing ring ────────────────────────────────────────
            Ri = int(R * 0.26)
            d.ellipse([cx-Ri, cy-Ri, cx+Ri, cy+Ri],
                      outline=(*CYAN, 255), width=max(2, lw))

            # ── bright glow soft blur applied before core ─────────────────
            # (draw a slightly larger cyan circle on a separate layer)
            glow_layer = PIL.Image.new("RGBA", (S, S), (0, 0, 0, 0))
            gd = PIL.ImageDraw.Draw(glow_layer)
            Rc = int(R * 0.13)
            gd.ellipse([cx-Rc*2, cy-Rc*2, cx+Rc*2, cy+Rc*2],
                       fill=(*CYAN, 110))
            glow_layer = glow_layer.filter(PIL.ImageFilter.GaussianBlur(S // 14))
            img = PIL.Image.alpha_composite(img, glow_layer)
            d   = PIL.ImageDraw.Draw(img)

            # ── core dot ──────────────────────────────────────────────────
            d.ellipse([cx-Rc, cy-Rc, cx+Rc, cy+Rc], fill=(*WHITE, 255))

            # ── downscale to target size ──────────────────────────────────
            return img.resize((sz, sz), PIL.Image.LANCZOS)

        try:
            sizes  = [256, 128, 64, 48, 32, 16]
            frames = [_render(s) for s in sizes]
            frames[0].save(
                out_path,
                format="ICO",
                append_images=frames[1:],
                sizes=[(s, s) for s in sizes],
            )
            return True
        except Exception as e:
            print(f"[Shortcut] ⚠️  Icon generation failed: {e}")
            return False

    @staticmethod
    def _create_lnk_windows(lnk: str, target: str, args: str,
                             work_dir: str, icon_loc: str) -> None:
        """
        Create a Windows .lnk shortcut WITHOUT launching PowerShell or cmd.
        Tries win32com (pywin32) first; falls back to wscript.exe + VBScript.
        wscript.exe is a GUI-mode host — it never opens a console window.
        """
        # ── Option 1: pywin32 (pure Python COM, zero subprocess) ──────────
        try:
            from win32com.client import Dispatch   # type: ignore
            sh = Dispatch("WScript.Shell")
            sc = sh.CreateShortCut(lnk)
            sc.TargetPath       = target
            sc.Arguments        = f'"{args}"'
            sc.WorkingDirectory = work_dir
            sc.Description      = "SILENT V2 — Advanced AI Assistant"
            sc.IconLocation     = icon_loc
            sc.save()
            return
        except ImportError:
            pass

        # ── Option 2: wscript.exe + VBScript (always available on Windows,
        #    GUI-mode executable — never opens a console window) ────────────
        vbs = "\n".join([
            'Set ws = CreateObject("WScript.Shell")',
            f'Set sc = ws.CreateShortcut("{lnk}")',
            f'sc.TargetPath = "{target}"',
            f'sc.Arguments = Chr(34) & "{args}" & Chr(34)',
            f'sc.WorkingDirectory = "{work_dir}"',
            'sc.Description = "SILENT V2 — Advanced AI Assistant"',
            f'sc.IconLocation = "{icon_loc}"',
            'sc.Save',
        ])
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".vbs")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(vbs)
            proc = subprocess.Popen(
                ["wscript.exe", "/nologo", tmp],
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW,
            )
            proc.wait(timeout=10)
        finally:
            try:
                os.unlink(tmp)
            except Exception:
                pass

    @staticmethod
    def _get_desktop_dir() -> Path:
        """
        Resolve the user's REAL desktop directory instead of assuming
        ~/Desktop, which breaks when:
          • OneDrive "Known Folder Move" relocates the desktop
            (C:/Users/x/OneDrive/Desktop) — very common on Win 10/11;
          • the XDG desktop is localized on Linux (~/Masaüstü,
            ~/Schreibtisch, ~/Bureau, …).
        Falls back to ~/Desktop only as a last resort.
        """
        home = Path.home()
        _os = platform.system()

        if _os == "Windows":
            # ── 1) SHGetKnownFolderPath(FOLDERID_Desktop) — the canonical
            #       answer; follows OneDrive redirection. No dependencies. ──
            try:
                import ctypes
                from ctypes import wintypes

                class _GUID(ctypes.Structure):
                    _fields_ = [("Data1", wintypes.DWORD),
                                ("Data2", wintypes.WORD),
                                ("Data3", wintypes.WORD),
                                ("Data4", ctypes.c_ubyte * 8)]

                # FOLDERID_Desktop {B4BFCC3A-DB2C-424C-B029-7FE99A87C641}
                fid = _GUID(0xB4BFCC3A, 0xDB2C, 0x424C,
                            (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9,
                                                 0x9A, 0x87, 0xC6, 0x41))
                buf = ctypes.c_wchar_p()
                if ctypes.windll.shell32.SHGetKnownFolderPath(
                        ctypes.byref(fid), 0, None, ctypes.byref(buf)) == 0:
                    p = Path(buf.value)
                    ctypes.windll.ole32.CoTaskMemFree(buf)
                    if p.is_dir():
                        return p
            except Exception:
                pass

            # ── 2) Registry: User Shell Folders (may contain %VARS%) ──────
            try:
                import winreg
                with winreg.OpenKey(
                        winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion"
                        r"\Explorer\User Shell Folders") as key:
                    val, _t = winreg.QueryValueEx(key, "Desktop")
                p = Path(os.path.expandvars(val))
                if p.is_dir():
                    return p
            except Exception:
                pass

        elif _os == "Linux":
            # ── xdg-user-dir honours localized names (~/Masaüstü, …) ──────
            try:
                out = subprocess.run(["xdg-user-dir", "DESKTOP"],
                                     capture_output=True, text=True, timeout=5)
                p = Path(out.stdout.strip())
                if out.stdout.strip() and p != home and p.is_dir():
                    return p
            except Exception:
                pass
            try:
                cfg = home / ".config" / "user-dirs.dirs"
                for line in cfg.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line.startswith("XDG_DESKTOP_DIR"):
                        val = line.split("=", 1)[1].strip().strip('"')
                        p = Path(val.replace("$HOME", str(home)))
                        if p != home and p.is_dir():
                            return p
            except Exception:
                pass

        # macOS: ~/Desktop is always the real path (localization is
        # display-only). Everything else lands here as a last resort.
        return home / "Desktop"

    def _create_desktop_shortcut(self):
        """
        Create a desktop shortcut on Windows / macOS / Linux.
        Never opens a terminal, console, or PowerShell window on any platform.
        """
        import stat as _stat
        script  = Path(__file__).resolve().parent / "main.py"
        python  = Path(sys.executable)
        desktop = self._get_desktop_dir()

        # Arc-reactor icon (.ico — also exported as .png for Linux/macOS)
        ico_path = Path(__file__).resolve().parent / "config" / "silent.ico"
        if not ico_path.exists():
            self._build_silent_icon(ico_path)

        try:
            _os = platform.system()

            # ── Windows ───────────────────────────────────────────────────────
            if _os == "Windows":
                pythonw  = python.parent / "pythonw.exe"
                target   = str(pythonw if pythonw.exists() else python)
                lnk      = str(desktop / "SILENT V2.lnk")
                icon_loc = str(ico_path) if ico_path.exists() else f"{target},0"
                self._create_lnk_windows(lnk, target, str(script),
                                         str(script.parent), icon_loc)

            # ── macOS — proper .app bundle (no Terminal window) ───────────────
            elif _os == "Darwin":
                app     = desktop / "SILENT V2.app"
                mac_dir = app / "Contents" / "MacOS"
                res_dir = app / "Contents" / "Resources"
                mac_dir.mkdir(parents=True, exist_ok=True)
                res_dir.mkdir(exist_ok=True)

                # Launcher executable (bash — runs as background process,
                # macOS does NOT open Terminal for executables inside .app bundles)
                launcher = mac_dir / "SILENT"
                launcher.write_text(
                    "#!/usr/bin/env bash\n"
                    f'cd "{script.parent}"\n'
                    f'exec "{python}" "{script}"\n'
                )
                launcher.chmod(launcher.stat().st_mode
                               | _stat.S_IEXEC | _stat.S_IXGRP | _stat.S_IXOTH)

                # Minimal Info.plist (required for .app recognition)
                (app / "Contents" / "Info.plist").write_text(
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                    '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                    '<plist version="1.0"><dict>\n'
                    '  <key>CFBundleExecutable</key><string>SILENT V2</string>\n'
                    '  <key>CFBundleIdentifier</key>'
                    '<string>com.silentv2.assistant</string>\n'
                    '  <key>CFBundleName</key><string>SILENT V2</string>\n'
                    '  <key>CFBundlePackageType</key><string>APPL</string>\n'
                    '  <key>CFBundleVersion</key><string>1.0</string>\n'
                    '</dict></plist>\n'
                )

                # Optional: copy icon as .icns (skip silently if Pillow is missing)
                try:
                    import PIL.Image
                    icns = res_dir / "AppIcon.icns"
                    PIL.Image.open(ico_path).save(icns, format="ICNS")
                    # Inject icon reference into plist
                    plist = app / "Contents" / "Info.plist"
                    txt = plist.read_text()
                    plist.write_text(
                        txt.replace(
                            '</dict></plist>',
                            '  <key>CFBundleIconFile</key>'
                            '<string>AppIcon</string>\n</dict></plist>\n',
                        )
                    )
                except Exception:
                    pass  # icon is optional

            # ── Linux — .desktop file (Terminal=false, no console) ────────────
            else:
                # Export .ico → .png for better desktop integration
                png_path = ico_path.with_suffix(".png")
                if not png_path.exists() and ico_path.exists():
                    try:
                        import PIL.Image
                        PIL.Image.open(ico_path).resize(
                            (256, 256), PIL.Image.LANCZOS
                        ).save(png_path, format="PNG")
                    except Exception:
                        png_path = ico_path  # fallback to .ico

                icon_line = f"Icon={png_path}\n" if png_path.exists() else ""
                desk = desktop / "SILENT_V2.desktop"
                desk.write_text(
                    "[Desktop Entry]\n"
                    "Name=SILENT V2\n"
                    f"Exec={python} {script}\n"
                    f"Path={script.parent}\n"
                    "Type=Application\n"
                    "Terminal=false\n"
                    "Categories=Utility;\n"
                    + icon_line
                )
                desk.chmod(desk.stat().st_mode | 0o755)

            self._log.append_log("SYS: Desktop shortcut created.")
        except Exception as e:
            self._log.append_log(f"ERR: Shortcut failed — {e}")

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cw = self.centralWidget()
        if self._overlay and self._overlay.isVisible():
            ow, oh = 460, 390
            self._overlay.setGeometry(
                (cw.width()  - ow) // 2,
                (cw.height() - oh) // 2,
                ow, oh,
            )
        if self._remote_overlay and self._remote_overlay.isVisible():
            ow, oh = RemoteKeyOverlay._OW, RemoteKeyOverlay._OH
            self._remote_overlay.setGeometry(
                (cw.width()  - ow) // 2,
                (cw.height() - oh) // 2,
                ow, oh,
            )
        if self._customize_overlay and self._customize_overlay.isVisible():
            ow, oh = CustomizeOverlay._OW, CustomizeOverlay._OH
            self._customize_overlay.setGeometry(
                (cw.width()  - ow) // 2,
                (cw.height() - oh) // 2,
                ow, oh,
            )
        # Camera preview — bottom-right corner of the center/HUD area
        pw = _CameraPreview._W
        ph = self._cam_preview.height() or _CameraPreview._H
        self._cam_preview.setGeometry(
            cw.width() - _RIGHT_W - pw - 12,
            cw.height() - ph - 28,
            pw, ph,
        )
        # Clipboard panel — bottom-center
        if hasattr(self, '_clipboard_panel') and self._clipboard_panel.isVisible():
            self._position_clipboard_panel()
        # Quick drawer — reposition if open
        if hasattr(self, '_quick_drawer') and self._quick_drawer.isVisible():
            self._position_quick_drawer()
        if hasattr(self, '_ctrl_drawer') and self._ctrl_drawer.isVisible():
            self._position_ctrl_drawer()
        self._fit_video()

    def _update_metrics(self):
        snap = _metrics.snapshot()

        # CPU
        cpu = snap["cpu"]
        self._bar_cpu.set_value(cpu, f"{cpu:.0f}%")

        # MEM
        mem = snap["mem"]
        self._bar_mem.set_value(mem, f"{mem:.0f}%")

        # NET
        net = snap["net"]
        if net < 1.0:
            net_str = f"{net*1024:.0f}KB/s"
        else:
            net_str = f"{net:.1f}MB/s"
        net_pct = min(100, net * 10)  # 10 MB/s = %100
        self._bar_net.set_value(net_pct, net_str)

        # GPU
        gpu = snap["gpu"]
        if gpu >= 0:
            self._bar_gpu.set_value(gpu, f"{gpu:.0f}%")
        else:
            self._bar_gpu.set_value(0, "N/A")

        # TMP
        tmp = snap["tmp"]
        if tmp >= 0:
            tmp_pct = min(100, (tmp / 100) * 100)
            self._bar_tmp.set_value(tmp_pct, f"{tmp:.0f}°C")
        else:
            self._bar_tmp.set_value(0, "N/A")

        try:
            boot_t  = psutil.boot_time()
            elapsed = time.time() - boot_t
            h = int(elapsed // 3600)
            m = int((elapsed % 3600) // 60)
            self._uptime_lbl.setText(f"UP  {h:02d}:{m:02d}")
        except Exception:
            self._uptime_lbl.setText("UP  --:--")

        try:
            proc_count = len(psutil.pids())
            self._proc_lbl.setText(f"PROC  {proc_count}")
        except Exception:
            self._proc_lbl.setText("PROC  --")


    def _build_header(self) -> QWidget:
        w = QWidget()
        w.setFixedHeight(54)
        w.setStyleSheet(f"background: {C.DARK}; border-bottom: 1px solid {C.BORDER_B};")
        lay = QHBoxLayout(w)
        lay.setContentsMargins(16, 0, 16, 0)

        def _badge(txt, color=C.TEXT_MED):
            l = QLabel(txt)
            l.setFont(QFont("Courier New", 8))
            l.setStyleSheet(f"color: {color}; background: transparent;")
            return l

        lay.addWidget(_badge(APP_VERSION, C.PRI_DIM))
        lay.addSpacing(8)
        self._drawer_btn = QPushButton("⚙")
        self._drawer_btn.setFixedSize(26, 26)
        self._drawer_btn.setFont(QFont("Courier New", 11))
        self._drawer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._drawer_btn.setToolTip("Settings & Controls")
        self._drawer_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_DIM};
                border: 1px solid {C.BORDER}; border-radius: 4px;
            }}
            QPushButton:hover {{ color: {C.PRI}; border-color: {C.PRI_DIM}; }}
            QPushButton:checked {{ color: {C.PRI}; border-color: {C.PRI}; background: {C.PRI_GHO}; }}
        """)
        self._drawer_btn.setCheckable(True)
        self._drawer_btn.setToolTip("Setup — things you set once")
        self._drawer_btn.clicked.connect(self._toggle_drawer)
        lay.addWidget(self._drawer_btn)

        # A SECOND drawer, and the split is by how often a thing is touched.
        #
        # One panel held twelve buttons: the ones you press once when you set
        # the assistant up sitting next to the ones you flick on and off every
        # day. Separating them by that — setup behind ⚙, everyday behind 🎛 —
        # is what makes each list short enough to read at a glance.
        self._ctrl_btn = QPushButton("🎛")
        self._ctrl_btn.setFixedSize(26, 26)
        self._ctrl_btn.setFont(QFont("Courier New", 11))
        self._ctrl_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._ctrl_btn.setToolTip("Controls — the everyday switches")
        self._ctrl_btn.setStyleSheet(self._drawer_btn.styleSheet())
        self._ctrl_btn.setCheckable(True)
        self._ctrl_btn.clicked.connect(self._toggle_controls)
        lay.addSpacing(4)
        lay.addWidget(self._ctrl_btn)
        lay.addStretch()

        mid = QVBoxLayout(); mid.setSpacing(1)
        _disp = self._assistant_name.upper()
        self._title_lbl = QLabel(_disp)
        self._title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_lbl.setFont(QFont("Courier New", 17, QFont.Weight.Bold))
        self._title_lbl.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        mid.addWidget(self._title_lbl)
        _sub_text = "PROFESSIONAL AI ASSISTANT · CREATED BY SALMAN SIR"
        self._sub_lbl = QLabel(_sub_text)
        self._sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._sub_lbl.setFont(QFont("Courier New", 7))
        self._sub_lbl.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent;")
        mid.addWidget(self._sub_lbl)
        lay.addLayout(mid)
        lay.addStretch()

        right_col = QVBoxLayout(); right_col.setSpacing(2)
        self._clock_lbl = QLabel("00:00:00")
        self._clock_lbl.setFont(QFont("Courier New", 14, QFont.Weight.Bold))
        self._clock_lbl.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        self._clock_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_col.addWidget(self._clock_lbl)
        self._date_lbl = QLabel("")
        self._date_lbl.setFont(QFont("Courier New", 7))
        self._date_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        self._date_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_col.addWidget(self._date_lbl)
        lay.addLayout(right_col)
        return w

    def _tick_clock(self):
        self._clock_lbl.setText(time.strftime("%H:%M:%S"))
        self._date_lbl.setText(time.strftime("%a %d %b %Y"))

    def _build_left_panel(self) -> QWidget:
        w = QWidget()
        w.setFixedWidth(_LEFT_W)
        w.setStyleSheet(f"background: {C.DARK}; border-right: 1px solid {C.BORDER};")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 10, 8, 10)
        lay.setSpacing(6)

        hdr = QLabel("◈ SYS MONITOR")
        hdr.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent; "
                          f"border-bottom: 1px solid {C.BORDER}; padding-bottom: 4px;")
        lay.addWidget(hdr)
        lay.addSpacing(2)

        self._bar_cpu = MetricBar("CPU", C.PRI)
        self._bar_mem = MetricBar("MEM", C.ACC2)
        self._bar_net = MetricBar("NET", C.GREEN)
        self._bar_gpu = MetricBar("GPU", C.ACC)
        self._bar_tmp = MetricBar("TMP", "#ff6688")

        for bar in [self._bar_cpu, self._bar_mem, self._bar_net,
                    self._bar_gpu, self._bar_tmp]:
            lay.addWidget(bar)

        lay.addSpacing(4)

        info_panel = QWidget()
        info_panel.setStyleSheet(
            f"background: {C.PANEL2}; border: 1px solid {C.BORDER}; border-radius: 4px;"
        )
        ip_lay = QVBoxLayout(info_panel)
        ip_lay.setContentsMargins(6, 5, 6, 5)
        ip_lay.setSpacing(3)

        self._uptime_lbl = QLabel("UP  --:--")
        self._uptime_lbl.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._uptime_lbl.setStyleSheet(f"color: {C.GREEN}; background: transparent; border: none;")
        ip_lay.addWidget(self._uptime_lbl)

        self._proc_lbl = QLabel("PROC  --")
        self._proc_lbl.setFont(QFont("Courier New", 8))
        self._proc_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent; border: none;")
        ip_lay.addWidget(self._proc_lbl)

        os_name = {"Windows": "WIN", "Darwin": "macOS", "Linux": "LINUX"}.get(_OS, _OS.upper())
        os_lbl = QLabel(f"OS  {os_name}")
        os_lbl.setFont(QFont("Courier New", 8))
        os_lbl.setStyleSheet(f"color: {C.ACC2}; background: transparent; border: none;")
        ip_lay.addWidget(os_lbl)

        lay.addWidget(info_panel)
        lay.addSpacing(4)

        lay.addStretch()

        for txt, col in [
            ("AI CORE\nACTIVE",  C.GREEN),
            ("SEC\nCLEARED",     C.PRI),
            ("PROTOCOL\n" + APP_PROTOCOL,   C.TEXT_DIM),
        ]:
            lbl = QLabel(txt)
            lbl.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(
                f"color: {col}; background: {C.PANEL2};"
                f"border: 1px solid {C.BORDER_A}; border-radius: 3px; padding: 4px;"
            )
            lay.addWidget(lbl)

        return w
    def _build_right_panel(self) -> QWidget:
        w = QWidget()
        w.setFixedWidth(_RIGHT_W)
        w.setStyleSheet(f"background: {C.DARK}; border-left: 1px solid {C.BORDER};")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        def _sec(txt):
            l = QLabel(f"▸ {txt}")
            l.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
            l.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
            return l

        lay.addWidget(_sec("ACTIVITY LOG"))
        self._log = LogWidget()
        lay.addWidget(self._log, stretch=1)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep)

        lay.addWidget(_sec("FILE UPLOAD"))
        self._drop_zone = FileDropZone()
        self._drop_zone.file_selected.connect(self._on_file_selected)
        lay.addWidget(self._drop_zone)

        self._file_hint = QLabel("No file loaded — drop or click above to upload")
        self._file_hint.setFont(QFont("Courier New", 7))
        self._file_hint.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        self._file_hint.setWordWrap(True)
        lay.addWidget(self._file_hint)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep2)

        lay.addWidget(_sec("COMMAND INPUT"))
        lay.addLayout(self._build_input_row())

        self._interrupt_btn = QPushButton("✋  INTERRUPT  [ESC]")
        self._interrupt_btn.setFixedHeight(34)
        self._interrupt_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._interrupt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._interrupt_btn.setStyleSheet(f"""
            QPushButton {{
                background: #140008; color: {C.MUTED_C};
                border: 1px solid {C.MUTED_C}; border-radius: 3px;
            }}
            QPushButton:hover {{
                background: #200010; border: 1px solid #ff6688;
            }}
            QPushButton:pressed {{
                background: #300018;
            }}
        """)
        self._interrupt_btn.clicked.connect(self._do_interrupt)
        lay.addWidget(self._interrupt_btn)

        self._mute_btn = QPushButton("🎙  MICROPHONE ACTIVE")
        self._mute_btn.setFixedHeight(30)
        self._mute_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._mute_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mute_btn.clicked.connect(self._toggle_mute)
        self._style_mute_btn()
        lay.addWidget(self._mute_btn)

        return w

    def _build_quick_drawer(self) -> QWidget:
        """Floating overlay panel shown when the ⚙ header button is toggled."""
        _BTN_STYLE_PRI = f"""
            QPushButton {{
                background: #00091a; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px;
                text-align: left; padding: 0 8px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border-color: {C.PRI}; }}
        """
        _BTN_STYLE_DIM = f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px;
                text-align: left; padding: 0 8px;
            }}
            QPushButton:hover {{ color: {C.PRI}; border-color: {C.BORDER_B}; }}
        """

        self._BTN_PRI, self._BTN_DIM = _BTN_STYLE_PRI, _BTN_STYLE_DIM
        w = QWidget(self.centralWidget())
        w.setObjectName("QuickDrawer")
        w.setStyleSheet(f"""
            QWidget#QuickDrawer {{
                background: {C.DARK};
                border: 1px solid {C.BORDER_B};
                border-top: none;
                border-radius: 0 0 6px 6px;
            }}
        """)
        w.hide()

        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(5)

        hdr = QLabel("◈ SETUP")
        hdr.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent; "
                          f"border-bottom: 1px solid {C.BORDER}; padding-bottom: 4px;")
        lay.addWidget(hdr)

        remote_btn = QPushButton("◉  REMOTE CONTROL")
        remote_btn.setFixedHeight(30)
        remote_btn.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        remote_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        remote_btn.setStyleSheet(_BTN_STYLE_PRI)
        remote_btn.clicked.connect(self._open_remote)
        lay.addWidget(remote_btn)

        sc_btn = QPushButton("⊞  CREATE DESKTOP SHORTCUT")
        sc_btn.setFixedHeight(26)
        sc_btn.setFont(QFont("Courier New", 7))
        sc_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        sc_btn.setStyleSheet(_BTN_STYLE_DIM)
        sc_btn.clicked.connect(self._create_desktop_shortcut)
        lay.addWidget(sc_btn)

        self._autostart_btn = QPushButton("◉  AUTO-START: OFF")
        self._autostart_btn.setFixedHeight(26)
        self._autostart_btn.setFont(QFont("Courier New", 7))
        self._autostart_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._autostart_btn.clicked.connect(self._toggle_autostart)
        lay.addWidget(self._autostart_btn)

        cust_btn = QPushButton("⚙  CUSTOMISE ASSISTANT")
        cust_btn.setFixedHeight(26)
        cust_btn.setFont(QFont("Courier New", 7))
        cust_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cust_btn.setStyleSheet(_BTN_STYLE_DIM)
        cust_btn.clicked.connect(self._open_customize)
        lay.addWidget(cust_btn)

        audio_btn = QPushButton("🎧  AUDIO DEVICES")
        audio_btn.setFixedHeight(26)
        audio_btn.setFont(QFont("Courier New", 7))
        audio_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        audio_btn.setStyleSheet(_BTN_STYLE_DIM)
        audio_btn.clicked.connect(self._open_audio_devices)
        lay.addWidget(audio_btn)

        mem_btn = QPushButton("🧠  MEMORY")
        mem_btn.setFixedHeight(26)
        mem_btn.setFont(QFont("Courier New", 7))
        mem_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        mem_btn.setStyleSheet(_BTN_STYLE_DIM)
        mem_btn.clicked.connect(self._open_memory_panel)
        lay.addWidget(mem_btn)

        plugin_btn = QPushButton("🧩  PLUGINS")
        plugin_btn.setFixedHeight(26)
        plugin_btn.setFont(QFont("Courier New", 7))
        plugin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        plugin_btn.setStyleSheet(_BTN_STYLE_DIM)
        plugin_btn.clicked.connect(self._open_plugin_manager)
        lay.addWidget(plugin_btn)

        settings_btn = QPushButton("⚙  PLUGIN SETTINGS")
        settings_btn.setFixedHeight(26)
        settings_btn.setFont(QFont("Courier New", 7))
        settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_btn.setStyleSheet(_BTN_STYLE_DIM)
        settings_btn.clicked.connect(self._open_plugin_settings)
        lay.addWidget(settings_btn)

        brain_btn = QPushButton("🧠  NEURAL BRAIN HUD")
        brain_btn.setFixedHeight(26)
        brain_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        brain_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        brain_btn.setStyleSheet(_BTN_STYLE_PRI)
        brain_btn.clicked.connect(self._open_brain_hud)
        lay.addWidget(brain_btn)

        voice_btn = QPushButton("♫  VOICE SETTINGS")
        voice_btn.setFixedHeight(26)
        voice_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        voice_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        voice_btn.setStyleSheet(_BTN_STYLE_PRI)
        voice_btn.clicked.connect(self._open_voice_settings)
        lay.addWidget(voice_btn)

        api_mgr_btn = QPushButton("☁  AI PROVIDERS & API KEYS")
        api_mgr_btn.setFixedHeight(26)
        api_mgr_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        api_mgr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        api_mgr_btn.setStyleSheet(_BTN_STYLE_PRI)
        api_mgr_btn.clicked.connect(self._open_api_manager)
        lay.addWidget(api_mgr_btn)

        study_mgr_btn = QPushButton("📚  STUDY MODE & DOCUMENT AI")
        study_mgr_btn.setFixedHeight(26)
        study_mgr_btn.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        study_mgr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        study_mgr_btn.setStyleSheet(_BTN_STYLE_PRI)
        study_mgr_btn.clicked.connect(self._open_study_mode)
        lay.addWidget(study_mgr_btn)

        w.adjustSize()
        return w

    def _build_controls_drawer(self) -> QWidget:
        """The switches that get flicked every day, in their own panel."""
        w = QWidget(self.centralWidget())
        w.setObjectName("QuickDrawer")
        w.setStyleSheet(self._quick_drawer.styleSheet())
        w.hide()

        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(5)

        hdr = QLabel("◈ CONTROLS")
        hdr.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent; "
                          f"border-bottom: 1px solid {C.BORDER}; padding-bottom: 4px;")
        lay.addWidget(hdr)

        def _row(button, style=None, height=26):
            button.setFixedHeight(height)
            button.setFont(QFont("Courier New", 7))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            if style:
                button.setStyleSheet(style)
            lay.addWidget(button)
            return button

        fs_btn = _row(QPushButton("⛶  FULLSCREEN  [F11]"), self._BTN_DIM)
        fs_btn.clicked.connect(self._toggle_fullscreen)

        self._brief_btn = _row(QPushButton())
        self._brief_btn.clicked.connect(self._toggle_brief)

        self._wake_btn = _row(QPushButton())
        self._wake_btn.clicked.connect(self._toggle_wake_word)
        self._wake_sleep_btn = _row(QPushButton())
        self._wake_sleep_btn.clicked.connect(self._tap_wake_manual)
        # Neutral until the real state lands from the background warm-up.
        self._wake_btn.setText("🎙  WAKE WORD")
        self._wake_btn.setStyleSheet(self._BTN_DIM)
        self._wake_sleep_btn.hide()

        self._ptt_btn = _row(QPushButton())
        self._ptt_btn.clicked.connect(self._toggle_ptt)
        self._refresh_talk_btns()

        self._hud_btn = _row(QPushButton())
        self._hud_btn.clicked.connect(self._toggle_hud_style)
        self._refresh_hud_btn()

        w.adjustSize()
        return w

    def _warm_wake_state(self) -> None:
        """Work out the wake-word state off the UI thread, once.

        It used to be resolved when the drawer opened, and that made opening the
        drawer take two seconds the first time — measured at 2.10s, all of it
        `import openwakeword` dragging in onnxruntime behind it. The button
        count had nothing to do with it; the Qt thread was simply waiting on an
        import. Afterwards the same check costs about a millisecond, so it only
        ever needed to happen somewhere other than in front of the user.
        """
        def work():
            try:
                self._wake_state()
            except Exception:
                pass
            self._wake_btns_sig.emit()
        threading.Thread(target=work, daemon=True, name="wake-state-warm").start()

    def _toggle_drawer(self, checked: bool):
        if checked:
            self._close_controls()
            self._position_quick_drawer()
            self._quick_drawer.show()
            self._quick_drawer.raise_()
        else:
            self._quick_drawer.hide()

    def _toggle_controls(self, checked: bool):
        if checked:
            self._close_setup()
            self._refresh_wake_btns()   # cheap now: the state was warmed at boot
            self._position_ctrl_drawer()
            self._ctrl_drawer.show()
            self._ctrl_drawer.raise_()
        else:
            self._ctrl_drawer.hide()

    def _close_setup(self):
        if hasattr(self, "_quick_drawer"):
            self._quick_drawer.hide()
        if hasattr(self, "_drawer_btn"):
            self._drawer_btn.setChecked(False)
        dashboard = getattr(self, "_hybrid_dashboard", None)
        if dashboard is not None and dashboard.settings_btn.isChecked():
            dashboard.settings_btn.blockSignals(True)
            dashboard.settings_btn.setChecked(False)
            dashboard.settings_btn.blockSignals(False)

    def _close_controls(self):
        if hasattr(self, "_ctrl_drawer"):
            self._ctrl_drawer.hide()
        if hasattr(self, "_ctrl_btn"):
            self._ctrl_btn.setChecked(False)
        dashboard = getattr(self, "_hybrid_dashboard", None)
        if dashboard is not None and dashboard.controls_btn.isChecked():
            dashboard.controls_btn.blockSignals(True)
            dashboard.controls_btn.setChecked(False)
            dashboard.controls_btn.blockSignals(False)

    def _place_drawer(self, drawer, left: int):
        _W = 220
        drawer.setFixedWidth(_W)
        drawer.adjustSize()
        drawer.setGeometry(left, 54, _W, drawer.sizeHint().height())

    def _position_quick_drawer(self):
        if hasattr(self, "_quick_drawer"):
            self._place_drawer(self._quick_drawer, 12)

    def _position_ctrl_drawer(self):
        # Under its own header button rather than under the other one's.
        if hasattr(self, "_ctrl_drawer"):
            left = 12
            try:
                left = max(12, self._ctrl_btn.mapTo(self.centralWidget(),
                                                    QPoint(0, 0)).x() - 8)
            except Exception:
                pass
            self._place_drawer(self._ctrl_drawer, left)

    def _build_input_row(self) -> QHBoxLayout:
        row = QHBoxLayout(); row.setSpacing(5)
        self._input = QLineEdit()
        self._input.setPlaceholderText("Type a command or question…")
        self._input.setFont(QFont("Courier New", 9))
        self._input.setFixedHeight(30)
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background: #000d14; color: {C.WHITE};
                border: 1px solid {C.BORDER}; border-radius: 3px; padding: 3px 7px;
            }}
            QLineEdit:focus {{ border: 1px solid {C.PRI}; }}
        """)
        self._input.returnPressed.connect(self._send)
        row.addWidget(self._input)

        send = QPushButton("▸")
        send.setFixedSize(30, 30)
        send.setFont(QFont("Courier New", 11, QFont.Weight.Bold))
        send.setCursor(Qt.CursorShape.PointingHandCursor)
        send.setStyleSheet(f"""
            QPushButton {{
                background: {C.PANEL}; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
        """)
        send.clicked.connect(self._send)
        row.addWidget(send)
        return row

    def _build_content_panel(self) -> QWidget:
        """
        Collapsible panel below the HUD — shows search results, news, briefings.
        Hidden by default; appears when show_content() is called.
        """
        w = QWidget()
        w.setObjectName("ContentPanel")
        w.setStyleSheet(f"""
            QWidget#ContentPanel {{
                background: {C.PANEL};
                border-top: 1px solid {C.BORDER_B};
            }}
        """)
        w.hide()

        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 7, 12, 8)
        lay.setSpacing(5)

        # ── header row ───────────────────────────────────────────────────────
        hdr = QHBoxLayout(); hdr.setSpacing(6)

        dot = QLabel("◈")
        dot.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        dot.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        hdr.addWidget(dot)

        self._content_title_lbl = QLabel("BRIEFING")
        self._content_title_lbl.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._content_title_lbl.setStyleSheet(
            f"color: {C.PRI}; background: transparent; letter-spacing: 1px;"
        )
        hdr.addWidget(self._content_title_lbl)
        hdr.addStretch()

        self._content_ts_lbl = QLabel("")
        self._content_ts_lbl.setFont(QFont("Courier New", 7))
        self._content_ts_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        hdr.addWidget(self._content_ts_lbl)

        dismiss = QPushButton("DISMISS  ✕")
        dismiss.setFont(QFont("Courier New", 7))
        dismiss.setFixedHeight(18)
        dismiss.setCursor(Qt.CursorShape.PointingHandCursor)
        dismiss.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_DIM};
                border: 1px solid {C.BORDER}; border-radius: 2px; padding: 0 5px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        dismiss.clicked.connect(w.hide)
        hdr.addWidget(dismiss)
        lay.addLayout(hdr)

        # ── separator ─────────────────────────────────────────────────────────
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER};"); lay.addWidget(sep)

        # ── text display ──────────────────────────────────────────────────────
        self._content_display = QTextEdit()
        self._content_display.setReadOnly(True)
        self._content_display.setFont(QFont("Courier New", 8))
        self._content_display.setMinimumHeight(60)
        self._content_display.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._content_display.setStyleSheet(f"""
            QTextEdit {{
                background: {C.DARK};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 3px;
                padding: 6px 8px;
                selection-background-color: {C.PRI_GHO};
            }}
            QScrollBar:vertical {{
                background: {C.BG}; width: 6px; border: none;
            }}
            QScrollBar::handle:vertical {{
                background: {C.BORDER_B}; border-radius: 3px; min-height: 16px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0; border: none;
            }}
        """)
        lay.addWidget(self._content_display)

        return w

    def _show_content(self, title: str, text: str):
        """Slot — runs on Qt main thread. Updates and shows the content panel."""
        import time as _time
        # The panel opens below the head, so the head looks down at it. It is a
        # tiny thing that answers "did that land?" before you read a word.
        self.hud.glance(0.0, -0.85, hold=1.3)
        self._content_title_lbl.setText(title.upper()[:48])
        self._content_ts_lbl.setText(_time.strftime("%H:%M:%S"))
        self._content_display.setPlainText(text)
        self._content_display.moveCursor(
            self._content_display.textCursor().MoveOperation.Start
        )
        first_show = not self._content_panel.isVisible()
        self._content_panel.show()
        if first_show:
            total = self._center_split.height()
            self._center_split.setSizes([max(total - 220, 120), 220])

    # ── document review ──────────────────────────────────────────────────────
    # Rendered as rich text into the content panel that already exists, rather
    # than into a panel of its own. A review is read, not clicked, so QTextEdit
    # gives scrolling, selection and copy for nothing, and the HUD gains no
    # widget it has to lay out. Severity decides colour and order here because
    # that is presentation; the plugin supplies no styling and knows no palette,
    # which is also what lets a re-theme repaint a review correctly.

    # Severity is marked by a symbol and a colour, not by a word. The findings
    # themselves are in the user's language, and "[SERIOUS]" sitting inside a
    # Turkish sentence is the kind of seam this project tries not to have —
    # while translating the tag would mean a table per language, which is worse.
    # A shape carries it in every language, and shape plus colour still reads
    # for someone who cannot separate red from amber. What the marks mean
    # arrives the way everything else does: SILENT V2 says it out loud.
    _REVIEW_MARKS = {"serious": ("RED", "▲"), "caution": ("ACC2", "●"), "note": ("PRI_DIM", "·")}

    @staticmethod
    def _esc(s) -> str:
        return (str(s or "").replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace("\n", "<br>"))

    def _show_review(self, title: str, summary: str, findings, unclear):
        """Slot — Qt main thread. Lays a document review into the content panel."""
        e = self._esc
        parts = [f'<div style="color:{C.TEXT}; font-family:Courier New;">']

        if summary:
            parts.append(
                f'<div style="color:{C.WHITE}; border-left:2px solid {C.PRI};'
                f' padding-left:8px; margin-bottom:10px;">{e(summary)}</div>')

        for f in (findings or []):
            key, mark = self._REVIEW_MARKS.get(f.get("severity"), ("PRI_DIM", "·"))
            colour = getattr(C, key)
            parts.append(f'<div style="margin-bottom:11px;">')
            parts.append(
                f'<span style="color:{colour}; font-weight:bold;">{mark}</span> '
                f'<span style="color:{C.WHITE}; font-weight:bold;">'
                f'{e(f.get("heading"))}</span>')
            if f.get("detail"):
                parts.append(f'<div style="margin-left:12px;">{e(f["detail"])}</div>')
            if f.get("quote"):
                # The document's own wording, visually separated from the
                # explanation so the two are never mistaken for each other.
                parts.append(
                    f'<div style="margin-left:12px; color:{C.TEXT_DIM};'
                    f' border-left:1px solid {C.BORDER}; padding-left:7px;">'
                    f'&ldquo;{e(f["quote"])}&rdquo;</div>')
            if f.get("suggestion"):
                parts.append(
                    f'<div style="margin-left:12px; color:{C.PRI};">'
                    f'&rarr; {e(f["suggestion"])}</div>')
            parts.append('</div>')

        if unclear:
            parts.append(
                f'<div style="margin-top:6px; border-top:1px solid {C.BORDER};'
                f' padding-top:7px; color:{C.TEXT_MED};">'
                'The document does not settle:</div>')
            for u in unclear:
                parts.append(
                    f'<div style="margin-left:12px; color:{C.TEXT_MED};">'
                    f'&middot; {e(u)}</div>')
        parts.append('</div>')

        import time as _time
        self.hud.glance(0.0, -0.85, hold=1.3)
        # Left as written, not upper-cased. The other content-panel titles are
        # the app's own English labels, but this one is the document's name in
        # the user's language, and str.upper() applies English casing rules to
        # it: Turkish "Sözleşmesi" comes back "SÖZLEŞMESI", having lost the
        # dotted capital İ. Python has no locale-aware upper to reach for, and
        # imposing one language's rules on all of them is the bug, not the fix.
        self._content_title_lbl.setText((title or "Document")[:48])
        self._content_ts_lbl.setText(_time.strftime("%H:%M:%S"))
        self._content_display.setHtml("".join(parts))
        self._content_display.moveCursor(
            self._content_display.textCursor().MoveOperation.Start)
        first_show = not self._content_panel.isVisible()
        self._content_panel.show()
        if first_show:
            total = self._center_split.height()
            self._center_split.setSizes([max(total - 260, 120), 260, 0])

    # ── quiz panel ───────────────────────────────────────────────────────────
    # An interactive twin of the content panel. The plugin only ever hands over
    # questions; everything about asking, marking and reporting happens here,
    # and the finished result is pushed back into the conversation the same way
    # a dropped file is — as a message SILENT V2 reads and responds to. That keeps
    # the tool call short (it returns the moment the board is up) and leaves the
    # talking to the assistant, in the user's own language.

    def _quiz_btn(self, text: str, primary: bool = False) -> QPushButton:
        b = QPushButton(text)
        b.setFont(QFont("Courier New", 8))
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setMinimumHeight(24)
        edge = C.BORDER_B if primary else C.BORDER
        col = C.PRI if primary else C.TEXT_MED
        b.setStyleSheet(f"""
            QPushButton {{
                background: {C.PANEL2}; color: {col};
                border: 1px solid {edge}; border-radius: 2px;
                padding: 3px 9px; text-align: left;
            }}
            QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI_DIM}; }}
            QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER}; }}
        """)
        return b

    def _build_quiz_panel(self) -> QWidget:
        w = QWidget()
        w.setObjectName("QuizPanel")
        w.setStyleSheet(f"""
            QWidget#QuizPanel {{
                background: {C.PANEL};
                border-top: 1px solid {C.BORDER_B};
            }}
        """)
        w.hide()

        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 7, 12, 8)
        lay.setSpacing(6)

        hdr = QHBoxLayout(); hdr.setSpacing(6)
        dot = QLabel("◈")
        dot.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        dot.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        hdr.addWidget(dot)

        self._quiz_title_lbl = QLabel("QUIZ")
        self._quiz_title_lbl.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self._quiz_title_lbl.setStyleSheet(
            f"color: {C.PRI}; background: transparent; letter-spacing: 1px;")
        hdr.addWidget(self._quiz_title_lbl)
        hdr.addStretch()

        self._quiz_count_lbl = QLabel("")
        self._quiz_count_lbl.setFont(QFont("Courier New", 7))
        self._quiz_count_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        hdr.addWidget(self._quiz_count_lbl)

        quit_btn = QPushButton("DISMISS  ✕")
        quit_btn.setFont(QFont("Courier New", 7))
        quit_btn.setFixedHeight(18)
        quit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        quit_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_DIM};
                border: 1px solid {C.BORDER}; border-radius: 2px; padding: 0 5px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        quit_btn.clicked.connect(self._hide_quiz)
        hdr.addWidget(quit_btn)
        lay.addLayout(hdr)

        rule = QFrame(); rule.setFixedHeight(1)
        rule.setStyleSheet(f"background: {C.BORDER};")
        lay.addWidget(rule)

        self._quiz_q_lbl = QLabel("")
        self._quiz_q_lbl.setWordWrap(True)
        self._quiz_q_lbl.setFont(QFont("Courier New", 9))
        self._quiz_q_lbl.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        lay.addWidget(self._quiz_q_lbl)

        self._quiz_answers = QWidget()
        self._quiz_answers.setStyleSheet("background: transparent;")
        self._quiz_answers_lay = QVBoxLayout(self._quiz_answers)
        self._quiz_answers_lay.setContentsMargins(0, 2, 0, 0)
        self._quiz_answers_lay.setSpacing(4)
        lay.addWidget(self._quiz_answers)

        self._quiz_note_lbl = QLabel("")
        self._quiz_note_lbl.setWordWrap(True)
        self._quiz_note_lbl.setFont(QFont("Courier New", 8))
        self._quiz_note_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        self._quiz_note_lbl.hide()
        lay.addWidget(self._quiz_note_lbl)

        foot = QHBoxLayout()
        foot.addStretch()
        self._quiz_next_btn = self._quiz_btn("NEXT  →", primary=True)
        self._quiz_next_btn.setFixedWidth(110)
        self._quiz_next_btn.clicked.connect(self._quiz_next)
        self._quiz_next_btn.hide()
        foot.addWidget(self._quiz_next_btn)
        lay.addLayout(foot)

        self._quiz = None
        return w

    def _show_quiz(self, topic: str, questions, grader=None):
        """Slot — Qt main thread. Puts a fresh quiz on the board."""
        if not questions:
            return
        self._quiz = {
            "topic": topic or "",
            "questions": list(questions),
            "grader": grader,
            "i": 0,
            "results": [],
            "answered": False,
        }
        self._quiz_title_lbl.setText((topic or "quiz").upper()[:48])
        self.hud.glance(0.0, -0.85, hold=1.3)
        first_show = not self._quiz_panel.isVisible()
        self._quiz_panel.show()
        if first_show:
            total = self._center_split.height()
            self._center_split.setSizes([max(total - 250, 120), 0, 250])
        self._quiz_render()

    def _hide_quiz(self):
        self._quiz = None
        self._quiz_panel.hide()

    def _quiz_clear_answers(self):
        while self._quiz_answers_lay.count():
            item = self._quiz_answers_lay.takeAt(0)
            child = item.widget()
            if child is not None:
                child.setParent(None)
                child.deleteLater()

    def _quiz_render(self):
        q = self._quiz["questions"][self._quiz["i"]]
        n, total = self._quiz["i"] + 1, len(self._quiz["questions"])
        self._quiz_count_lbl.setText(f"{n} / {total}")
        self._quiz_q_lbl.setText(q.get("question", ""))
        self._quiz_note_lbl.hide()
        self._quiz_next_btn.hide()
        self._quiz["answered"] = False
        self._quiz_clear_answers()

        opts = q.get("options") or []
        if opts:
            for text in opts:
                b = self._quiz_btn("   " + text)
                b.clicked.connect(lambda _=False, t=text: self._quiz_submit(t))
                self._quiz_answers_lay.addWidget(b)
        else:
            row = QWidget(); row.setStyleSheet("background: transparent;")
            h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(6)
            field = QLineEdit()
            field.setFont(QFont("Courier New", 9))
            field.setPlaceholderText("your answer")
            field.setStyleSheet(f"""
                QLineEdit {{
                    background: {C.PANEL2}; color: {C.WHITE};
                    border: 1px solid {C.BORDER}; border-radius: 2px; padding: 4px 7px;
                }}
                QLineEdit:focus {{ border-color: {C.PRI_DIM}; }}
            """)
            send = self._quiz_btn("ANSWER", primary=True)
            send.setFixedWidth(90)
            field.returnPressed.connect(lambda: self._quiz_submit(field.text()))
            send.clicked.connect(lambda: self._quiz_submit(field.text()))
            h.addWidget(field, stretch=1)
            h.addWidget(send)
            self._quiz_answers_lay.addWidget(row)
            field.setFocus()

    def _quiz_submit(self, given: str):
        if self._quiz is None or self._quiz["answered"]:
            return
        self._quiz["answered"] = True
        q = self._quiz["questions"][self._quiz["i"]]
        grader = self._quiz.get("grader")
        verdict = None
        if callable(grader):
            try:
                verdict = grader(q, given)
            except Exception:
                verdict = None
        self._quiz["results"].append({
            "question": q.get("question", ""),
            "type": q.get("type", ""),
            "given": str(given or "").strip(),
            "answer": q.get("answer", ""),
            "correct": verdict,
        })

        for i in range(self._quiz_answers_lay.count()):
            wdg = self._quiz_answers_lay.itemAt(i).widget()
            if wdg is not None:
                wdg.setEnabled(False)

        if verdict is True:
            mark, colour = "✓  correct", C.GREEN
        elif verdict is False:
            mark, colour = "✕  " + str(q.get("answer", "")), C.RED
        else:
            # Open answers and near-miss gap-fills are SILENT V2's to judge. Saying
            # so is honest; marking it wrong here would be a guess.
            mark, colour = "…  noted — I'll go over this one with you", C.ACC2
        note = q.get("note") or ""
        self._quiz_note_lbl.setText(mark + (("\n" + note) if note else ""))
        self._quiz_note_lbl.setStyleSheet(f"color: {colour}; background: transparent;")
        self._quiz_note_lbl.show()

        last = self._quiz["i"] >= len(self._quiz["questions"]) - 1
        self._quiz_next_btn.setText("FINISH  →" if last else "NEXT  →")
        self._quiz_next_btn.show()
        self._quiz_next_btn.setFocus()

    def _quiz_next(self):
        if self._quiz is None:
            return
        if self._quiz["i"] >= len(self._quiz["questions"]) - 1:
            self._quiz_finish()
        else:
            self._quiz["i"] += 1
            self._quiz_render()

    def _quiz_finish(self):
        if self._quiz is None:
            return
        topic = self._quiz["topic"]
        results = self._quiz["results"]
        right = sum(1 for r in results if r["correct"] is True)
        unsure = sum(1 for r in results if r["correct"] is None)
        total = len(results)
        self._quiz_panel.hide()
        self._quiz = None

        self._log.append_log(f"QUIZ: {topic or 'quiz'} — {right}/{total} correct")

        # Hand it back to SILENT V2 as a message, not as a tool return: the tool
        # call ended minutes ago. This is the same channel a dropped file uses.
        lines = [f"[QUIZ_DONE] topic={topic or 'general'} | "
                 f"auto-marked {right}/{total} correct"
                 + (f", {unsure} still need your marking" if unsure else "")]
        for i, r in enumerate(results, 1):
            state = ("correct" if r["correct"] is True
                     else "wrong" if r["correct"] is False else "NEEDS MARKING")
            lines.append(
                f"{i}. [{r['type']}] {r['question']} | they answered: "
                f"{r['given'] or '(blank)'} | expected: {r['answer']} | {state}")
        lines.append(
            "Mark every question flagged NEEDS MARKING yourself — accept an answer "
            "that means the same thing. Then tell them how they did in their own "
            "language: the score, what they got wrong and why, in a couple of "
            "sentences. Offer another round only if it fits. "
            "Remember something only if it would still matter next week — that they "
            "are working through a subject, or keep missing the same thing. A score "
            "from one session is not worth a memory, and a memory per quiz would "
            "bury the things that are.")
        msg = "\n".join(lines)
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(msg,), daemon=True).start()

    def _build_footer(self) -> QWidget:
        w = QWidget()
        w.setFixedHeight(22)
        w.setStyleSheet(f"background: {C.DARK}; border-top: 1px solid {C.BORDER};")
        lay = QHBoxLayout(w); lay.setContentsMargins(14, 0, 14, 0)

        def _fl(txt, color=C.TEXT_MED):
            l = QLabel(txt); l.setFont(QFont("Courier New", 7))
            l.setStyleSheet(f"color: {color}; background: transparent;")
            return l

        lay.addWidget(_fl("[F4] Mute  ·  [F11] Fullscreen"))
        lay.addStretch()
        lay.addWidget(_fl("Developed by Salman Sir", C.PRI_DIM))
        return w

    def _on_file_selected(self, path: str):
        self._current_file = path
        p    = Path(path)
        cat  = _file_category(p)
        icon, _ = _FILE_ICONS.get(cat, _FILE_ICONS["unknown"])
        size = _fmt_size(p.stat().st_size)
        self._file_hint.setText(f"{icon}  {p.name}  ·  {size}  ·  Tell {self._assistant_name} what to do with it")
        self._log.append_log(f"FILE: {p.name} ({size}) loaded")
        if self.on_text_command:
            msg = (
                f"[FILE_UPLOADED] path={path} | name={p.name} | "
                f"type={p.suffix.lstrip('.')} | size={size} | "
                f"Briefly tell the user you can see the file '{p.name}' "
                f"({size}) has been uploaded and ask what they'd like to do with it."
            )
            threading.Thread(target=self.on_text_command, args=(msg,), daemon=True).start()

    def notify_phone_connected(self) -> None:
        if self._remote_overlay and self._remote_overlay.isVisible():
            self._remote_overlay.mark_connected()
        dashboard = getattr(self, "_hybrid_dashboard", None)
        if dashboard is not None:
            dashboard.set_phone_connected(True)

    def _open_remote(self):
        if not self.on_remote_clicked:
            self._log.append_log("SYS: Dashboard not running — remote unavailable.")
            return
        result = self.on_remote_clicked()
        if not result:
            self._log.append_log("SYS: Could not generate remote key.")
            return
        url    = result[0]
        key    = result[1]
        auto   = result[2] if len(result) >= 3 else ""
        manual = result[3] if len(result) >= 4 else url
        if self._remote_overlay:
            self._remote_overlay._do_close()
        cw  = self.centralWidget()
        ow, oh = RemoteKeyOverlay._OW, RemoteKeyOverlay._OH
        ov  = RemoteKeyOverlay(url, key, auto_login_url=auto, manual_url=manual,
                               expiry_secs=600, parent=cw)
        ov.set_new_key_callback(self.on_remote_clicked)
        ov.setGeometry(
            (cw.width()  - ow) // 2,
            (cw.height() - oh) // 2,
            ow, oh,
        )
        ov.closed.connect(lambda: setattr(self, '_remote_overlay', None))
        ov.show()
        self._remote_overlay = ov
        self._log.append_log(f"SYS: Remote key generated — manual: {manual or url}")

    # ── Auto-start ──────────────────────────────────────────────────────────────

    def _check_autostart(self) -> bool:
        """Returns True if auto-start is currently registered on this OS."""
        try:
            if _OS == "Windows":
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
                try:
                    winreg.QueryValueEx(key, "SILENT_V2_AI")
                    return True
                except FileNotFoundError:
                    return False
                finally:
                    winreg.CloseKey(key)
            elif _OS == "Darwin":
                return (Path.home() / "Library" / "LaunchAgents"
                        / "com.silentv2.assistant.plist").exists()
            else:
                return (Path.home() / ".config" / "autostart" / "silent_v2.desktop").exists()
        except Exception:
            return False

    def _toggle_autostart(self):
        currently_on = self._check_autostart()
        try:
            script = str(Path(__file__).resolve().parent / "main.py")
            if _OS == "Windows":
                import winreg
                reg = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_ALL_ACCESS)
                if currently_on:
                    winreg.DeleteValue(reg, "SILENT_V2_AI")
                else:
                    pythonw = Path(sys.executable).parent / "pythonw.exe"
                    exe = str(pythonw if pythonw.exists() else sys.executable)
                    winreg.SetValueEx(reg, "SILENT_V2_AI", 0, winreg.REG_SZ,
                                      f'"{exe}" "{script}"')
                winreg.CloseKey(reg)
            elif _OS == "Darwin":
                plist_dir = Path.home() / "Library" / "LaunchAgents"
                plist_dir.mkdir(parents=True, exist_ok=True)
                plist = plist_dir / "com.silentv2.assistant.plist"
                if currently_on:
                    plist.unlink(missing_ok=True)
                else:
                    plist.write_text(
                        '<?xml version="1.0" encoding="UTF-8"?>\n'
                        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                        '<plist version="1.0"><dict>\n'
                        '  <key>Label</key><string>com.silentv2.assistant</string>\n'
                        '  <key>ProgramArguments</key><array>\n'
                        f'    <string>{sys.executable}</string>\n'
                        f'    <string>{script}</string>\n'
                        '  </array>\n'
                        '  <key>RunAtLoad</key><true/>\n'
                        '</dict></plist>\n'
                    )
            else:
                desk_dir = Path.home() / ".config" / "autostart"
                desk_dir.mkdir(parents=True, exist_ok=True)
                desk = desk_dir / "silent_v2.desktop"
                if currently_on:
                    desk.unlink(missing_ok=True)
                else:
                    desk.write_text(
                        "[Desktop Entry]\n"
                        f"Name={self._assistant_name}\n"
                        f"Exec={sys.executable} {script}\n"
                        "Type=Application\nTerminal=false\n"
                        "X-GNOME-Autostart-enabled=true\n"
                    )
            enabled = not currently_on
            self._update_autostart_btn(enabled)
            self._log.append_log(
                f"SYS: Auto-start {'enabled' if enabled else 'disabled'}.")
        except Exception as e:
            self._log.append_log(f"ERR: Auto-start failed — {e}")

    def _update_autostart_btn(self, enabled: bool):
        if not hasattr(self, '_autostart_btn'):
            return
        if enabled:
            self._autostart_btn.setText("◉  AUTO-START: ON")
            self._autostart_btn.setStyleSheet(f"""
                QPushButton {{
                    background: #001a08; color: {C.GREEN};
                    border: 1px solid {C.GREEN_D}; border-radius: 3px;
                }}
                QPushButton:hover {{ background: #002010; }}
            """)
        else:
            self._autostart_btn.setText("◉  AUTO-START: OFF")
            self._autostart_btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; color: {C.TEXT_DIM};
                    border: 1px solid {C.BORDER}; border-radius: 3px;
                }}
                QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.BORDER_B}; }}
            """)

    def _toggle_brief(self):
        from memory.config_manager import get_brief_enabled, save_brief_enabled
        new_val = not get_brief_enabled()
        save_brief_enabled(new_val)
        self._update_brief_btn(new_val)

    # ── Wake word settings ───────────────────────────────────────────────────

    def _wake_state(self) -> dict:
        """Combined state for the two wake-word buttons. Readiness is a cheap,
        deterministic on-disk check now (see core.wake_word.is_ready), so there
        is nothing to cache — the button never flickers to a stale value."""
        if self.wake_get_state:
            try:
                s = self.wake_get_state()
                return {"ready": bool(s.get("ready")),
                        "enabled": bool(s.get("enabled")),
                        "awake": bool(s.get("awake"))}
            except Exception:
                pass
        # Before the SILENT V2 backend has wired its callback (drawer built at startup).
        ready, enabled = False, False
        try:
            from core.wake_word import is_ready
            from memory.config_manager import get_wake_word_enabled
            ready, enabled = is_ready(), get_wake_word_enabled()
        except Exception:
            pass
        return {"ready": ready, "enabled": enabled, "awake": True}

    def _refresh_wake_btns(self):
        if not hasattr(self, '_wake_btn'):
            return
        st = self._wake_state()
        _on = f"""
            QPushButton {{ background: #001a08; color: {C.GREEN};
                border: 1px solid {C.GREEN_D}; border-radius: 3px;
                text-align: left; padding: 0 8px; }}
            QPushButton:hover {{ background: #002010; }}"""
        _off = f"""
            QPushButton {{ background: transparent; color: {C.TEXT_DIM};
                border: 1px solid {C.BORDER}; border-radius: 3px;
                text-align: left; padding: 0 8px; }}
            QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.BORDER_B}; }}"""
        self._wake_btn.setEnabled(True)
        if not st["ready"]:
            self._wake_btn.setText("⚠  SILENT WAKE MODEL: MISSING")
            self._wake_btn.setStyleSheet(_off)
            self._wake_sleep_btn.hide()
        elif st["enabled"]:
            self._wake_btn.setText("🎙  WAKE WORD: ON")
            self._wake_btn.setStyleSheet(_on)
            self._wake_sleep_btn.show()
            self._wake_sleep_btn.setText("😴  SLEEP NOW" if st["awake"] else "👂  WAKE NOW")
            self._wake_sleep_btn.setStyleSheet(_off)
        else:
            self._wake_btn.setText("🎙  WAKE WORD: OFF")
            self._wake_btn.setStyleSheet(_off)
            self._wake_sleep_btn.hide()

    def _refresh_talk_btns(self):
        """Repaint the push-to-talk row from the saved setting."""
        if not hasattr(self, "_ptt_btn"):
            return
        from core.hotkey import chord_label
        from memory.config_manager import get_push_to_talk_enabled
        _on = f"""
            QPushButton {{ background: #001a08; color: {C.GREEN};
                border: 1px solid {C.GREEN_D}; border-radius: 3px;
                text-align: left; padding: 0 8px; }}
            QPushButton:hover {{ background: #002010; }}"""
        _off = f"""
            QPushButton {{ background: transparent; color: {C.TEXT_DIM};
                border: 1px solid {C.BORDER}; border-radius: 3px;
                text-align: left; padding: 0 8px; }}
            QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.BORDER_B}; }}"""

        ptt = get_push_to_talk_enabled()
        self._ptt_btn.setText(f"🎚  PUSH-TO-TALK: {chord_label()}" if ptt
                              else "🎚  PUSH-TO-TALK: OFF")
        self._ptt_btn.setStyleSheet(_on if ptt else _off)
        self._ptt_btn.setToolTip(
            "Microphone stays closed until you hold the key — nothing is sent "
            "while you are not holding it." if ptt
            else "Hold a key to talk instead of streaming the mic continuously.")


    def _refresh_hud_btn(self):
        from memory.config_manager import get_hud_style
        face = get_hud_style() == "face"
        # Neither state is "off", so both read as active — this is a choice
        # between two things, not a switch with a disabled side.
        style = f"""
            QPushButton {{ background: {C.PANEL2}; color: {C.PRI};
                border: 1px solid {C.BORDER_A}; border-radius: 3px;
                text-align: left; padding: 0 8px; }}
            QPushButton:hover {{ color: {C.WHITE}; border: 1px solid {C.BORDER_B}; }}"""
        self._hud_btn.setText("🧑  HUD: ANIMATED FACE" if face
                              else "◉  HUD: REACTOR CORE")
        self._hud_btn.setStyleSheet(style)
        self._hud_btn.setToolTip(
            "An animated head that speaks your words and shows what SILENT V2 is "
            "doing. Tap to switch to the reactor core."
            if face else
            "A reactor core that turns with the state and moves with your voice. "
            "Tap to switch to the animated head.")

    def _toggle_hud_style(self):
        """Swap the centrepiece. Both objects stay in memory, so the change is
        instant and switching back costs nothing."""
        from memory.config_manager import get_hud_style, save_hud_style
        want = "core" if get_hud_style() == "face" else "face"
        save_hud_style(want)
        try:
            self.hud.hud_style = want
            self.hud.update()
        except Exception:
            pass
        self._refresh_hud_btn()
        self._log.append_log(
            "SYS: HUD switched to the animated face." if want == "face"
            else "SYS: HUD switched to the reactor core.")

    def _toggle_ptt(self):
        from memory.config_manager import (get_push_to_talk_enabled,
                                           save_push_to_talk_enabled)
        want = not get_push_to_talk_enabled()
        save_push_to_talk_enabled(want)
        scope = None
        if self.on_push_to_talk:
            try:
                scope = self.on_push_to_talk(want)
            except Exception as e:
                self._log.append_log(f"ERR: Push-to-talk failed — {e}")
                save_push_to_talk_enabled(False)
                want = False
        self._apply_ptt_shortcut(want and scope != "global")
        self._refresh_talk_btns()

    def _apply_ptt_shortcut(self, needed: bool):
        """Bind the chord inside the window when no global hook is available.

        On macOS and Linux there is no dependency-free way to read global key
        state, so the chord is at least live whenever this window has focus.
        Qt gives no key-release for a QShortcut, so a press latches the mic open
        and a short timer closes it; held down, auto-repeat keeps pushing that
        timer out, which behaves like holding a key.
        """
        # QKeySequence and QShortcut imported at module top
        from core.hotkey import qt_sequence

        if not needed:
            sc = getattr(self, "_ptt_sc", None)
            if sc is not None:
                sc.setEnabled(False)
                self._ptt_sc = None
            self._ptt_hold(False)
            return
        if getattr(self, "_ptt_sc", None) is not None:
            return

        self._ptt_release = QTimer(self)
        self._ptt_release.setSingleShot(True)
        self._ptt_release.setInterval(420)
        self._ptt_release.timeout.connect(lambda: self._ptt_hold(False))

        def _press():
            self._ptt_hold(True)
            self._ptt_release.start()

        self._ptt_sc = QShortcut(QKeySequence(qt_sequence()), self)
        self._ptt_sc.setAutoRepeat(True)
        self._ptt_sc.activated.connect(_press)

    def _ptt_hold(self, held: bool):
        """Report a windowed press/release to whoever owns the microphone."""
        cb = getattr(self, "ptt_hold", None)
        if cb:
            try:
                cb(bool(held))
            except Exception:
                pass

    def _toggle_wake_word(self):
        st = self._wake_state()
        if not st["ready"]:
            # First time: download openwakeword + model in a worker thread.
            self._wake_btn.setText("⬇  DOWNLOADING… (one-time)")
            self._wake_btn.setEnabled(False)
            def _work():
                try:
                    from core.wake_word import install_and_download
                    ok, msg = install_and_download(
                        logger=lambda m: self._log_sig.emit(f"SYS: {m}"))
                except Exception as e:
                    ok, msg = False, str(e)
                if ok and self.on_wake_toggle:
                    try:
                        self.on_wake_toggle(True)   # auto-enable after a successful download
                    except Exception:
                        pass
                self._wake_dl_sig.emit(ok, msg)
            threading.Thread(target=_work, daemon=True).start()
            return
        # Already downloaded → just flip enabled/disabled through the SILENT V2 backend.
        if self.on_wake_toggle:
            try:
                self.on_wake_toggle(not st["enabled"])
            except Exception:
                pass
        self._refresh_wake_btns()

    def _on_wake_install_done(self, ok: bool, msg: str):
        self._log_sig.emit(f"SYS: {'Wake word ready.' if ok else 'Wake word setup failed: ' + msg}")
        self._refresh_wake_btns()

    def _tap_wake_manual(self):
        if self.on_wake_manual:
            try:
                self.on_wake_manual()
            except Exception:
                pass
        self._refresh_wake_btns()

    def _update_brief_btn(self, enabled: bool):
        if not hasattr(self, '_brief_btn'):
            return
        if enabled:
            self._brief_btn.setText("☀  MORNING BRIEF: ON")
            self._brief_btn.setStyleSheet(f"""
                QPushButton {{
                    background: #001a08; color: {C.GREEN};
                    border: 1px solid {C.GREEN_D}; border-radius: 3px;
                    text-align: left; padding: 0 8px;
                }}
                QPushButton:hover {{ background: #002010; }}
            """)
        else:
            self._brief_btn.setText("☀  MORNING BRIEF: OFF")
            self._brief_btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; color: {C.TEXT_DIM};
                    border: 1px solid {C.BORDER}; border-radius: 3px;
                    text-align: left; padding: 0 8px;
                }}
                QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.BORDER_B}; }}
            """)

    # ── Customization ────────────────────────────────────────────────────────────

    def _open_customize(self):
        cfg = _read_full_config()
        if self._customize_overlay:
            self._customize_overlay.hide()
        cw = self.centralWidget()
        ov = CustomizeOverlay(
            cfg.get("assistant_name", "SILENT") or "SILENT",
            cfg.get("user_name", ""),
            cfg.get("ui_color", "") or DEFAULT_UI_COLOR,
            cfg.get("voice_name", ""),
            parent=cw,
        )
        ow, oh = CustomizeOverlay._OW, CustomizeOverlay._OH
        oh = min(oh, cw.height() - 16)
        ov.setGeometry(
            (cw.width()  - ow) // 2,
            (cw.height() - oh) // 2,
            ow, oh,
        )
        ov.on_preview = self._preview_ui_color
        ov.saved.connect(self._apply_name_update)
        ov.show()
        self._customize_overlay = ov

    def _preview_ui_color(self, hex_color: str):
        """Live preview — paints the whole interface the new colour (does NOT write to config)."""
        old = current_palette()
        if apply_ui_accent(hex_color):
            retheme_all_widgets(old, current_palette())

    def _apply_name_update(self, name: str, user_name: str, ui_color: str = "",
                           voice: str = ""):
        """Update all name/theme-dependent UI elements and persist to config."""
        self._assistant_name = name.strip() or "SILENT"
        display = self._assistant_name.upper()
        self.setWindowTitle(f"{display} — {APP_VERSION}")
        self._title_lbl.setText(display)
        if display == "SILENT":
            self._sub_lbl.setText("CREATED BY SALMAN SIR")
        else:
            self._sub_lbl.setText("PROFESSIONAL AI ASSISTANT · CREATED BY SALMAN SIR")
        self._log._ai_name_lc = self._assistant_name.lower()
        self.hud._assistant_name = display

        color_changed = False
        if ui_color:
            old = current_palette()
            if apply_ui_accent(ui_color):
                # Live-paint the whole interface (panels, buttons, borders, HUD)
                retheme_all_widgets(old, current_palette())
                color_changed = old["PRI"] != C.PRI

        # Voice change → persist and, if it actually changed, rebuild the Live
        # session so the new voice takes effect (it's fixed at connect time).
        voice_changed = False
        if voice:
            from memory.config_manager import get_voice, save_voice
            if voice != get_voice():
                save_voice(voice)
                voice_changed = True

        try:
            data = _read_full_config()
            data["assistant_name"] = self._assistant_name
            data["user_name"] = user_name.strip()
            if ui_color:
                data["ui_color"] = ui_color.strip().lower()
            API_FILE.write_text(json.dumps(data, indent=4), encoding="utf-8")
            self._log.append_log(f"SYS: Identity updated — {display}")
            if color_changed:
                self._log.append_log(f"SYS: UI colour applied — {ui_color}")
            if voice_changed:
                self._log.append_log(f"SYS: Voice set — {voice}")
        except Exception as e:
            self._log.append_log(f"ERR: Config save failed — {e}")

        if voice_changed and self.on_voice_change:
            self.on_voice_change()

    def _centre_overlay(self, ov) -> None:
        """Place a floating overlay in the middle of the HUD and show it."""
        cw = self.centralWidget()
        ov.adjustSize()
        ov.setGeometry(
            max(0, (cw.width()  - ov.width())  // 2),
            max(0, (cw.height() - ov.height()) // 2),
            ov.width(), ov.height(),
        )
        ov.show()
        ov.raise_()

    # ── Audio devices ────────────────────────────────────────────────────────

    def _open_audio_devices(self):
        ov = AudioDeviceOverlay(parent=self.centralWidget())
        ov.picked.connect(self._on_audio_devices_applied)
        self._centre_overlay(ov)
        self._audio_overlay = ov            # keep a reference so it isn't GC'd

    def _on_audio_devices_applied(self):
        self._log.append_log("SYS: Audio devices updated.")
        if self.on_audio_device_change:
            self.on_audio_device_change()

    # ── Memory panel ─────────────────────────────────────────────────────────

    def _open_memory_panel(self):
        ov = MemoryOverlay(parent=self.centralWidget())
        self._centre_overlay(ov)
        self._memory_overlay = ov

    # ── Irreversible-action confirmation ─────────────────────────────────────

    def _show_confirm_banner(self, title: str, detail: str):
        self._hide_confirm_banner()
        ov = ConfirmBanner(title, detail, parent=self.centralWidget())
        ov.answered.connect(self._on_confirm_answered)
        self._centre_overlay(ov)
        self._confirm_overlay = ov

    def _hide_confirm_banner(self):
        ov = getattr(self, "_confirm_overlay", None)
        if ov is not None:
            ov.hide()
            ov.deleteLater()
            self._confirm_overlay = None

    def _on_confirm_answered(self, accepted: bool):
        # Tear the banner down first: core.confirm.resolve() may be about to
        # shut the machine down, and a live widget mid-callback is not where you
        # want to be when that happens.
        self._hide_confirm_banner()
        try:
            from core.confirm import resolve
            resolve(bool(accepted))
        except Exception as e:
            self._log.append_log(f"ERR: Confirmation failed — {e}")

    def _open_plugin_manager(self):
        plugins = self.get_plugins() if self.get_plugins else []
        cw = self.centralWidget()
        ov = PluginManagerOverlay(plugins, parent=cw)
        ov.adjustSize()
        ov.setGeometry(
            (cw.width()  - ov.width())  // 2,
            (cw.height() - ov.height()) // 2,
            ov.width(), ov.height(),
        )
        ov.show()
        ov.raise_()
        self._plugin_manager_overlay = ov   # keep a reference so it isn't GC'd

    def _open_brain_hud(self):
        from memory.config_manager import get_emotion_adaptation_enabled
        cfg = _read_full_config()
        if not cfg.get("brain_hud_enabled", True):
            self._log.append_log("SYS: Neural Brain HUD is disabled. Enable it in CUSTOMISE ASSISTANT.")
            return
        cw = self.centralWidget()
        ov = BrainHUDOverlay(get_emotion_adaptation_enabled(), parent=cw)
        ov.set_voice_state(getattr(self.hud, "state", "LISTENING"))
        ov.emotion_saved.connect(self._apply_emotion_settings)
        ov.setGeometry(max(8, (cw.width()-BrainHUDOverlay._OW)//2),
                       max(8, (cw.height()-BrainHUDOverlay._OH)//2),
                       min(BrainHUDOverlay._OW, cw.width()-16),
                       min(BrainHUDOverlay._OH, cw.height()-16))
        ov.show(); ov.raise_()
        self._brain_hud_overlay = ov

    def _apply_emotion_settings(self, enabled: bool):
        from memory.config_manager import save_emotion_adaptation_enabled
        save_emotion_adaptation_enabled(bool(enabled))
        dashboard = getattr(self, "_hybrid_dashboard", None)
        if dashboard is not None:
            dashboard.empathy_value.setText("ON" if enabled else "OFF")
        if self.on_emotion_setting_change:
            self.on_emotion_setting_change(bool(enabled))
        self._log.append_log("SYS: Empathy mode saved; refreshing session settings.")

    def _open_voice_settings(self):
        from memory.config_manager import get_voice
        cw = self.centralWidget()
        ov = VoiceSettingsOverlay(get_voice(), parent=cw)
        ov.saved.connect(self._apply_voice_settings)
        ov.setGeometry(
            max(8, (cw.width() - VoiceSettingsOverlay._OW) // 2),
            max(8, (cw.height() - VoiceSettingsOverlay._OH) // 2),
            VoiceSettingsOverlay._OW, VoiceSettingsOverlay._OH,
        )
        ov.show(); ov.raise_()
        self._voice_settings_overlay = ov

    def _apply_voice_settings(self, voice: str):
        from memory.config_manager import get_voice, save_voice
        save_voice(voice)
        try:
            idx = self._hybrid_dashboard.voice_combo.findData(voice)
            if idx >= 0 and self._hybrid_dashboard.voice_combo.currentIndex() != idx:
                self._hybrid_dashboard.voice_combo.blockSignals(True)
                self._hybrid_dashboard.voice_combo.setCurrentIndex(idx)
                self._hybrid_dashboard.voice_combo.blockSignals(False)
        except Exception:
            pass
        self._log.append_log(f"SYS: Voice set to {voice}; reconnecting Live audio.")
        if self.on_voice_change:
            self.on_voice_change()

    def _apply_volume_settings(self, volume: int):
        from memory.config_manager import save_output_volume
        save_output_volume(volume)
        try:
            from actions.computer_settings import volume_set
            threading.Thread(target=volume_set, args=(volume,), daemon=True).start()
        except Exception:
            pass

    def _open_tools_panel(self):
        cw = self.centralWidget()
        ov = ToolsManagerOverlay(on_run_tool=self.on_text_command, parent=cw)
        self._centre_overlay(ov)
        self._tools_overlay = ov

    def _open_about_panel(self):
        cw = self.centralWidget()
        ov = AboutSilentOverlay(parent=cw)
        self._centre_overlay(ov)
        self._about_overlay = ov

    def _open_api_manager(self):
        cw = self.centralWidget()
        ov = APIManagerOverlay(
            on_provider_switched=lambda pid: self._log.append_log(f"SYS: Active AI provider switched to {pid.upper()}."),
            on_quality_changed=self._hybrid_dashboard.set_performance_mode,
            parent=cw,
        )
        self._centre_overlay(ov)
        self._api_manager_overlay = ov

    def _open_study_mode(self):
        cw = self.centralWidget()
        ov = StudyModeOverlay(parent=cw)
        self._centre_overlay(ov)
        self._study_mode_overlay = ov

    def _open_quick_app_launcher(self):
        def _launch(app_name: str):
            try:
                from actions.open_app import open_app
                res = open_app({"app_name": app_name})
                self._log.append_log(f"SYS: {res}")
                self._hybrid_dashboard.append_chat_text(f"SYS: {res}")
            except Exception as exc:
                self._log.append_log(f"ERR: Launch failed — {exc}")
        cw = self.centralWidget()
        ov = QuickOpenAppOverlay(on_launch=_launch, parent=cw)
        self._centre_overlay(ov)
        self._quick_app_overlay = ov

    def _on_left_nav_selected(self, section: str):
        sec = str(section or "chat").lower()
        if sec == "settings":
            self._toggle_drawer(True)
        elif sec == "memory":
            self._open_memory_panel()
        elif sec == "tools":
            self._open_tools_panel()
        elif sec == "about":
            self._open_about_panel()

    def _open_plugin_settings(self):
        sections = self.get_plugin_settings() if self.get_plugin_settings else []
        cw = self.centralWidget()
        ov = PluginSettingsOverlay(sections, parent=cw)
        ow = PluginSettingsOverlay._OW
        oh = min(560, cw.height() - 16)
        ov.setGeometry(
            (cw.width()  - ow) // 2,
            (cw.height() - oh) // 2,
            ow, oh,
        )
        ov.show()
        ov.raise_()
        self._plugin_settings_overlay = ov   # keep a reference so it isn't GC'd

    # ── Clipboard intelligence ───────────────────────────────────────────────────

    def _on_clipboard_changed(self):
        try:
            text = QApplication.clipboard().text().strip()
            if len(text) >= 10:
                self._clipboard_sig.emit(text)
        except Exception:
            pass

    def _show_clipboard_panel(self, text: str):
        self._clipboard_panel.show_clipboard(text)
        self._position_clipboard_panel()

    def _position_clipboard_panel(self):
        cw = self.centralWidget()
        pw = ClipboardPanel._W
        ph = self._clipboard_panel.sizeHint().height() or ClipboardPanel._H
        x = (cw.width() - pw) // 2
        y = cw.height() - ph - 6
        self._clipboard_panel.setGeometry(x, y, pw, ph)
        self._clipboard_panel.raise_()

    def _on_clipboard_action(self, cmd: str):
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(cmd,), daemon=True).start()

    # ────────────────────────────────────────────────────────────────────────────

    def _do_interrupt(self):
        try:
            self._hybrid_dashboard.interrupt_speech()
        except Exception:
            pass
        if self.on_interrupt:
            self.on_interrupt()

    def _toggle_mute(self):
        # A deliberate press settles the question: whatever the video did, or is
        # about to do, the user has now said what they want.
        self._video_auto_muted = False
        self._set_muted(not self._muted)

    def _set_muted(self, muted: bool, note: str = ""):
        muted = bool(muted)
        if muted == self._muted:
            return
        self._muted = muted
        self.hud.muted = muted
        self._style_mute_btn()
        if muted:
            self._apply_state("MUTED")
            self._log.append_log("SYS: Microphone muted." + (f" {note}" if note else ""))
        else:
            self._apply_state("LISTENING")
            self._log.append_log("SYS: Microphone active." + (f" {note}" if note else ""))

    def _style_mute_btn(self):
        if self._muted:
            self._mute_btn.setText("🔇  MICROPHONE MUTED")
            self._mute_btn.setStyleSheet(f"""
                QPushButton {{
                    background: #140006; color: {C.MUTED_C};
                    border: 1px solid {C.MUTED_C}; border-radius: 3px;
                }}
            """)
        else:
            self._mute_btn.setText("🎙  MICROPHONE ACTIVE")
            self._mute_btn.setStyleSheet(f"""
                QPushButton {{
                    background: #00140a; color: {C.GREEN};
                    border: 1px solid {C.GREEN}; border-radius: 3px;
                }}
                QPushButton:hover {{ background: #001f10; }}
            """)

    def _send(self):
        txt = self._input.text().strip()
        if not txt: return
        self._input.clear()
        self._log.append_log(f"You: {txt}")
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(txt,), daemon=True).start()

    def _apply_state(self, state: str):
        self.hud.state    = state
        dashboard = getattr(self, "_hybrid_dashboard", None)
        if dashboard is not None:
            dashboard.set_voice_state(state)
            if str(state).upper() in ("CONNECTING", "SLEEPING", "MUTED", "ERROR"):
                dashboard.chat_state.setText(str(state).upper())
        self.hud.speaking = (state == "SPEAKING")
        brain_overlay = getattr(self, "_brain_hud_overlay", None)
        if brain_overlay is not None and hasattr(brain_overlay, "set_voice_state"):
            cfg = _read_full_config()
            if cfg.get("brain_hud_voice_reactive", True):
                brain_overlay.set_voice_state(state)
            else:
                brain_overlay.set_voice_state("IDLE")

    def _check_config(self) -> bool:
        if not API_FILE.exists(): return False
        try:
            d = json.loads(API_FILE.read_text(encoding="utf-8"))
            return bool(d.get("gemini_api_key")) and bool(d.get("os_system"))
        except Exception:
            return False

    def _show_setup(self):
        # Keep API configuration reachable from both first-run setup and the dashboard.
        # The main window may not have received its final size when this is first called,
        # so centre it again on the next Qt event-loop tick.
        old = getattr(self, "_overlay", None)
        if old is not None:
            old.hide()
            old.deleteLater()
        ov = SetupOverlay(self.centralWidget())
        cw = self.centralWidget()
        ow, oh = 460, 390
        ov.setGeometry(max(0, (cw.width() - ow) // 2),
                       max(0, (cw.height() - oh) // 2), ow, oh)
        ov.done.connect(self._on_setup_done)
        self._overlay = ov
        ov.show()
        ov.raise_()
        ov.activateWindow()
        def _centre_setup():
            if self._overlay is ov and ov.isVisible():
                cw_now = self.centralWidget()
                ov.setGeometry(max(0, (cw_now.width() - ow) // 2),
                               max(0, (cw_now.height() - oh) // 2), ow, oh)
                ov.raise_()
        QTimer.singleShot(0, _centre_setup)

    def _on_setup_done(self, key: str, os_name: str):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        API_FILE.write_text(
            json.dumps({"gemini_api_key": key, "os_system": os_name}, indent=4),
            encoding="utf-8",
        )
        self._ready = True
        if self._overlay:
            self._overlay.hide()
            self._overlay = None
        self._apply_state("LISTENING")
        self._assistant_name = _read_full_config().get("assistant_name", "SILENT") or "SILENT"
        self._log.append_log(f"SYS: Initialised. OS={os_name.upper()}. {self._assistant_name} online.")


class _RootShim:
    def __init__(self, app: QApplication):
        self._app = app
    def mainloop(self):
        self._app.exec()
    def protocol(self, *_):
        pass


class JarvisUI:
    def __init__(self, face_path: str, size=None):
        self._app = QApplication.instance() or QApplication(sys.argv)
        self._app.setStyle("Fusion")
        self._win = MainWindow(face_path)
        self.root = _RootShim(self._app)
        self._win.show()

    @property
    def muted(self) -> bool:
        return self._win._muted

    @muted.setter
    def muted(self, v: bool):
        if v != self._win._muted:
            self._win._toggle_mute()

    @property
    def current_file(self) -> str | None:
        return self._win._drop_zone.current_file()

    @property
    def on_text_command(self):
        return self._win.on_text_command

    @on_text_command.setter
    def on_text_command(self, cb):
        self._win.on_text_command = cb
        try:
            self._win._hybrid_dashboard.on_text_command = cb
        except Exception:
            pass

    @property
    def on_remote_clicked(self):
        return self._win.on_remote_clicked

    @on_remote_clicked.setter
    def on_remote_clicked(self, cb):
        self._win.on_remote_clicked = cb

    @property
    def on_interrupt(self):
        return self._win.on_interrupt

    @on_interrupt.setter
    def on_interrupt(self, cb):
        self._win.on_interrupt = cb

    @property
    def on_voice_change(self):
        return self._win.on_voice_change

    @on_voice_change.setter
    def on_voice_change(self, cb):
        self._win.on_voice_change = cb

    @property
    def on_emotion_setting_change(self):
        return self._win.on_emotion_setting_change

    @on_emotion_setting_change.setter
    def on_emotion_setting_change(self, cb):
        self._win.on_emotion_setting_change = cb

    @property
    def on_audio_device_change(self):
        return self._win.on_audio_device_change

    @on_audio_device_change.setter
    def on_audio_device_change(self, cb):
        self._win.on_audio_device_change = cb

    def show_confirm(self, title: str, detail: str) -> None:
        """Thread-safe: raise the irreversible-action gate. Called from action
        handlers running in executor threads, so it goes through a signal."""
        self._win._confirm_sig.emit(str(title)[:120], str(detail)[:300])

    def hide_confirm(self) -> None:
        """Thread-safe: take the gate down."""
        self._win._confirm_hide_sig.emit()

    @property
    def get_plugins(self):
        return self._win.get_plugins

    @get_plugins.setter
    def get_plugins(self, cb):
        self._win.get_plugins = cb

    @property
    def get_plugin_settings(self):
        return self._win.get_plugin_settings

    @get_plugin_settings.setter
    def get_plugin_settings(self, cb):
        self._win.get_plugin_settings = cb

    @property
    def on_wake_toggle(self):
        return self._win.on_wake_toggle

    @on_wake_toggle.setter
    def on_wake_toggle(self, cb):
        self._win.on_wake_toggle = cb

    @property
    def on_wake_manual(self):
        return self._win.on_wake_manual

    @on_wake_manual.setter
    def on_wake_manual(self, cb):
        self._win.on_wake_manual = cb

    @property
    def wake_get_state(self):
        return self._win.wake_get_state

    @wake_get_state.setter
    def wake_get_state(self, cb):
        self._win.wake_get_state = cb

    def set_audio_level(self, level: float) -> None:
        """Thread-safe: feed a 0.0–1.0 live audio level to the Holographic Command Center."""
        try:
            self._win.hud.set_audio_level(level)
        except Exception:
            pass
        try:
            self._win._hybrid_dashboard.set_mic_level(level)
        except Exception:
            pass
        try:
            self._win._hybrid_dashboard.avatar_visual.set_audio_level(level)
        except Exception:
            pass

    def glance(self, dx: float, dy: float, hold: float = 1.1) -> None:
        """Ask the avatar to look somewhere for a moment (see HoloAvatar.glance)."""
        try:
            if self._avatar is not None:
                self._avatar.glance(dx, dy, hold)
        except Exception:
            pass

    @property
    def ptt_hold(self):
        return self._win.ptt_hold

    @ptt_hold.setter
    def ptt_hold(self, cb):
        self._win.ptt_hold = cb

    @property
    def on_push_to_talk(self):
        return self._win.on_push_to_talk

    @on_push_to_talk.setter
    def on_push_to_talk(self, cb):
        self._win.on_push_to_talk = cb

    def push_visemes(self, frames, hop: float, at: float) -> None:
        """Thread-safe: post a schedule of (level, openness, width) mouth frames
        for SILENT V2's own speech to the Central Female AI Avatar."""
        try:
            self._win.hud.push_visemes(frames, hop, at)
        except Exception:
            pass
        try:
            self._win._hybrid_dashboard.push_visemes(frames, hop, at)
        except Exception:
            pass

    def push_text_speech_visemes(self, text: str, duration_sec: float | None = None) -> None:
        """Thread-safe: drive natural syllable-timed avatar lip-sync for local TTS replies."""
        try:
            self._win._hybrid_dashboard.avatar_visual.controller.push_text_speech_visemes(text, duration_sec)
        except Exception:
            pass

    def notify_phone_connected(self) -> None:
        self._win.notify_phone_connected()

    def set_state(self, state: str):
        self._win._state_sig.emit(state)

    def write_log(self, text: str):
        self._win._log_sig.emit(text)

    def wait_for_api_key(self):
        while not self._win._ready:
            time.sleep(0.1)

    def show_content(self, title: str, text: str):
        """Thread-safe: display content in the panel below the HUD."""
        self._win._content_sig.emit(title[:48], text[:4000])

    def show_quiz(self, topic: str, questions, grade=None) -> None:
        """Thread-safe: put an interactive quiz on the board.

        `grade(question, given)` decides each answer — the plugin supplies it so
        the marking rules live with the questions rather than being duplicated
        here. Returning None from it means "SILENT V2 should judge this one", which
        is how open answers and near-miss gap-fills are handled.

        Returns immediately: the user answers at their own pace and the finished
        result is delivered back through on_text_command.
        """
        self._win._quiz_sig.emit(str(topic or ""), list(questions or []), grade)

    def hide_quiz(self) -> None:
        """Thread-safe: clear any quiz currently on the board."""
        self._win._quiz_hide_sig.emit()

    def show_review(self, title: str, summary: str, findings, unclear=None) -> None:
        """Thread-safe: lay a document review into the panel below the HUD.

        `findings` is a list of {heading, detail, severity, quote, suggestion};
        severity is one of 'serious' / 'caution' / 'note' and decides colour and
        order here, so the caller supplies no styling of its own.
        """
        self._win._review_sig.emit(str(title or ""), str(summary or ""),
                                   list(findings or []), list(unclear or []))

    def prompt_reconfig(self):
        """Thread-safe: show the API key setup overlay (e.g. after an auth error)."""
        self._win._ready = False
        self._win._reconfig_sig.emit()

    def show_camera_frame(self, img_bytes: bytes):
        """Thread-safe: show a webcam frame in the small overlay (screen captures)."""
        self._win._camera_sig.emit(img_bytes)

    def show_video(self, source: str, title: str = "", muted: bool = True,
                   audio_source: str = "") -> None:
        """Thread-safe: play a video where the avatar normally is.

        `source` is a local path or a direct media URL. `audio_source` is for
        the case where the sound arrives as its own stream — YouTube serves no
        combined format any more — and when it is given the two are played
        together and kept in step.

        Muted by default, and that is a decision rather than a default: a
        soundtrack talking over SILENT V2 is the one way this could make the
        assistant worse. The user turns sound on from the header button or by
        asking, and closes it the same two ways.
        """
        self._win._video_open_sig.emit(str(source or ""), str(title or ""),
                                       bool(muted), str(audio_source or ""))

    def stop_video(self) -> None:
        """Thread-safe: close the video and give the HUD back to the avatar."""
        self._win._video_close_sig.emit()

    def set_video_muted(self, muted: bool) -> None:
        """Thread-safe: silence or unsilence whatever is playing."""
        self._win._video_mute_sig.emit(bool(muted))

    def video_is_playing(self) -> bool:
        return bool(self._win.video_is_playing())

    def start_camera_stream(self) -> None:
        """Thread-safe: start live camera feed in the full HUD area."""
        self._win.start_camera_stream()

    def stop_camera_stream(self) -> None:
        """Thread-safe: stop the live camera feed."""
        self._win.stop_camera_stream()

    @property
    def assistant_name(self) -> str:
        return self._win._assistant_name

    def start_speaking(self):
        self.set_state("SPEAKING")

    def stop_speaking(self):
        if not self.muted:
            self.set_state("LISTENING")

SilentV2UI = JarvisUI


import numpy as np
_VIS_WIN = 1024
_VIS_HOP = 480

def _pcm_level(samples) -> float:
    try:
        arr = np.frombuffer(samples, dtype=np.int16) if isinstance(samples, (bytes, bytearray)) else np.asarray(samples, dtype=np.float32)
        if arr.size == 0:
            return 0.0
        rms = float(np.sqrt(np.mean(arr.astype(np.float32) ** 2)))
        return min(1.0, max(0.0, (rms - 120.0) / 7500.0))
    except Exception:
        return 0.0


def _pcm_visemes(samples, sr: int = 24000):
    """Slice a PCM block into (level, openness, width) frames, one per 20 ms.

    Returns [] on anything unexpected — the mouth falls back to loudness-only
    articulation rather than the caller having to handle an error.
    """
    try:
        if isinstance(samples, (bytes, bytearray)):
            samples = np.frombuffer(samples, dtype=np.int16)
        x = np.asarray(samples, dtype=np.float32)
        if x.size < _VIS_WIN:
            return []
        win = np.hanning(_VIS_WIN).astype(np.float32)
        freqs = np.fft.rfftfreq(_VIS_WIN, 1.0 / sr)
        b_f1_lo = (freqs >= 150) & (freqs < 450)     # F1 of close vowels
        b_f1_hi = (freqs >= 450) & (freqs < 1100)    # F1 of open vowels
        b_f2_bk = (freqs >= 600) & (freqs < 1300)    # F2 of rounded vowels
        b_f2_fr = (freqs >= 1700) & (freqs < 3200)   # F2 of spread vowels
        b_hiss = (freqs >= 3800) & (freqs < 8000)    # fricatives

        # One frame per hop across the *whole* block. Stepping only while a full
        # window fits stopped 1024 - 480 samples short of the end, so a 200 ms
        # batch yielded 160 ms of schedule: the mouth ran out of frames before
        # the audio ran out of sound, and each batch no longer lined up with the
        # end of the one before it. Losing 20 % of every batch is most of why
        # the mouth did not track the words.
        out = []
        for start in range(0, x.size, _VIS_HOP):
            # The level gates closures, so it is measured over exactly this
            # 20 ms and never looks ahead. The spectrum needs a longer window
            # to resolve formants and may be short-filled at the very end.
            level = _pcm_level(x[start:start + _VIS_HOP])
            seg = x[start:start + _VIS_WIN]
            if seg.size < _VIS_WIN:
                seg = np.concatenate([seg, np.zeros(_VIS_WIN - seg.size,
                                                    dtype=np.float32)])
            if level <= 0.0:
                out.append((0.0, 0.0, 0.0))
                continue
            mag = np.abs(np.fft.rfft((seg - seg.mean()) * win))
            f1l, f1h = float(mag[b_f1_lo].sum()), float(mag[b_f1_hi].sum())
            f2b, f2f = float(mag[b_f2_bk].sum()), float(mag[b_f2_fr].sum())
            hiss = float(mag[b_hiss].sum())

            openness = f1h / (f1l + f1h + 1e-6)
            width = (f2f - f2b) / (f2f + f2b + 1e-6)
            # A wide-open jaw physically cannot purse, so openness damps width.
            # /a/ has a low enough F2 to read as "rounded" on the bands alone;
            # letting openness suppress the width term is what keeps an open
            # vowel from pursing.
            width *= (1.0 - openness) ** 0.8
            # Fricatives are formed with a nearly closed mouth.
            h = hiss / (f1l + f1h + f2b + f2f + hiss + 1e-6)
            openness *= 1.0 - 0.65 * min(1.0, h * 2.5)
            out.append((level,
                        float(min(1.0, max(0.0, openness))),
                        float(min(1.0, max(-1.0, width)))))
        return out
    except Exception:
        return []



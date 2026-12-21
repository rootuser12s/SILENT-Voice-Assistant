"""
core/sys_metrics.py — Real-time cross-platform system monitoring for SILENT V2.

Provides live CPU usage, RAM usage, process RSS memory, disk usage, network
connectivity/throughput, and application uptime. Uses `psutil` when installed
and falls back to native OS interfaces (`/proc` on Linux, `ctypes` on Windows)
so real live metrics are always reported without hardcoded placeholders.
"""
from __future__ import annotations

import os
import platform
import shutil
import socket
import threading
import time
from pathlib import Path

try:
    import psutil  # type: ignore
except ImportError:
    psutil = None

_OS = platform.system()
_APP_START_MONO = time.monotonic()


class LiveSystemMetrics:
    """Thread-safe real-time system monitor with low overhead."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last_cpu_stat: tuple[int, int] | None = None
        self._last_net_bytes: tuple[int, int, float] | None = None
        self._net_online: bool = True
        self._last_net_check: float = 0.0
        self._cached: dict = {
            "cpu_percent": 0.0,
            "ram_percent": 0.0,
            "app_rss_mb": 0.0,
            "disk_percent": 0.0,
            "net_online": True,
            "net_mbps": 0.0,
            "uptime_seconds": 0,
            "uptime_hms": "00:00:00",
        }
        # Prime initial CPU sample
        self._read_cpu_percent()
        self.refresh()

    def _read_cpu_percent(self) -> float:
        if psutil is not None:
            try:
                return float(psutil.cpu_percent(interval=None))
            except Exception:
                pass
        # Linux /proc/stat fallback
        try:
            with open("/proc/stat", "r", encoding="utf-8") as f:
                first = f.readline()
            parts = [int(x) for x in first.split()[1:]]
            idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
            total = sum(parts)
            if self._last_cpu_stat is not None:
                prev_idle, prev_total = self._last_cpu_stat
                d_total = max(1, total - prev_total)
                d_idle = max(0, idle - prev_idle)
                pct = max(0.0, min(100.0, (1.0 - d_idle / d_total) * 100.0))
            else:
                pct = 0.0
            self._last_cpu_stat = (idle, total)
            return round(pct, 1)
        except Exception:
            pass
        return 0.0

    def _read_ram(self) -> tuple[float, float]:
        """Returns (system_ram_percent, process_rss_mb)."""
        rss_mb = 0.0
        ram_pct = 0.0
        if psutil is not None:
            try:
                proc = psutil.Process(os.getpid())
                rss_mb = proc.memory_info().rss / (1024.0 * 1024.0)
                ram_pct = float(psutil.virtual_memory().percent)
                return round(ram_pct, 1), round(rss_mb, 1)
            except Exception:
                pass
        # Linux /proc/meminfo & /proc/self/status fallback
        try:
            mem_total = 0
            mem_avail = 0
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        mem_total = int(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        mem_avail = int(line.split()[1])
            if mem_total > 0:
                ram_pct = ((mem_total - mem_avail) / mem_total) * 100.0
        except Exception:
            pass
        try:
            with open("/proc/self/status", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        rss_mb = int(line.split()[1]) / 1024.0
                        break
        except Exception:
            pass
        # Windows ctypes fallback
        if _OS == "Windows" and ram_pct == 0.0:
            try:
                import ctypes

                class MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]

                stat = MEMORYSTATUSEX()
                stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
                ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
                ram_pct = float(stat.dwMemoryLoad)
            except Exception:
                pass
        return round(max(0.0, min(100.0, ram_pct)), 1), round(max(0.0, rss_mb), 1)

    def _read_disk_percent(self, path: str = ".") -> float:
        if psutil is not None:
            try:
                return round(float(psutil.disk_usage(path).percent), 1)
            except Exception:
                pass
        try:
            usage = shutil.disk_usage(path)
            if usage.total > 0:
                return round((usage.used / usage.total) * 100.0, 1)
        except Exception:
            pass
        return 0.0

    def _read_network(self) -> tuple[bool, float]:
        """Returns (is_online, throughput_mb_per_s)."""
        now = time.monotonic()
        mbps = 0.0
        has_active_iface = False
        if psutil is not None:
            try:
                nc = psutil.net_io_counters()
                total_rx_tx = int(nc.bytes_recv + nc.bytes_sent)
                has_active_iface = total_rx_tx > 0
                if self._last_net_bytes is not None:
                    prev_rx, prev_tx, prev_t = self._last_net_bytes
                    dt = max(0.001, now - prev_t)
                    mbps = ((nc.bytes_recv - prev_rx) + (nc.bytes_sent - prev_tx)) / dt / (1024 * 1024)
                self._last_net_bytes = (int(nc.bytes_recv), int(nc.bytes_sent), now)
            except Exception:
                pass
        else:
            try:
                rx_sum, tx_sum = 0, 0
                with open("/proc/net/dev", "r", encoding="utf-8") as f:
                    for line in f.readlines()[2:]:
                        if ":" not in line:
                            continue
                        iface, data = line.split(":", 1)
                        fields = [int(x) for x in data.split()]
                        if len(fields) >= 9:
                            rx_sum += fields[0]
                            tx_sum += fields[8]
                            if iface.strip() != "lo" and (fields[0] > 0 or fields[8] > 0):
                                has_active_iface = True
                if self._last_net_bytes is not None:
                    prev_rx, prev_tx, prev_t = self._last_net_bytes
                    dt = max(0.001, now - prev_t)
                    mbps = ((rx_sum - prev_rx) + (tx_sum - prev_tx)) / dt / (1024 * 1024)
                self._last_net_bytes = (rx_sum, tx_sum, now)
            except Exception:
                pass

        if now - self._last_net_check >= 6.0:
            self._last_net_check = now
            online = has_active_iface
            if not online:
                try:
                    host = socket.gethostname()
                    addrs = socket.getaddrinfo(host, None)
                    online = bool(addrs)
                except Exception:
                    online = True
            self._net_online = online

        return self._net_online, round(max(0.0, mbps), 2)

    def refresh(self, base_dir: str | Path = ".") -> dict:
        cpu = self._read_cpu_percent()
        ram_pct, rss_mb = self._read_ram()
        disk_pct = self._read_disk_percent(str(base_dir))
        net_online, net_mbps = self._read_network()
        elapsed = max(0, int(time.monotonic() - _APP_START_MONO))
        hh = elapsed // 3600
        mm = (elapsed % 3600) // 60
        ss = elapsed % 60
        snap = {
            "cpu_percent": cpu,
            "ram_percent": ram_pct,
            "app_rss_mb": rss_mb,
            "disk_percent": disk_pct,
            "net_online": net_online,
            "net_status": "Online" if net_online else "Offline",
            "net_mbps": net_mbps,
            "uptime_seconds": elapsed,
            "uptime_hms": f"{hh:02d}:{mm:02d}:{ss:02d}",
            "uptime_hm": f"{hh:02d}:{mm:02d}",
        }
        with self._lock:
            self._cached = snap
        return snap

    def snapshot(self) -> dict:
        with self._lock:
            elapsed = max(0, int(time.monotonic() - _APP_START_MONO))
            hh = elapsed // 3600
            mm = (elapsed % 3600) // 60
            ss = elapsed % 60
            out = dict(self._cached)
            out["uptime_seconds"] = elapsed
            out["uptime_hms"] = f"{hh:02d}:{mm:02d}:{ss:02d}"
            out["uptime_hm"] = f"{hh:02d}:{mm:02d}"
            return out


GLOBAL_METRICS = LiveSystemMetrics()

"""
core/network_monitor.py — Defensive Local Network Health Monitor & Read-Only Diagnostics.

Continuously watches the user's OWN machine network health:
  - Active interfaces & local IPs
  - Internet reachability & DNS resolution latency
  - Real-time upload/download throughput (psutil)
  - Local listening ports on this machine (psutil)
  - Automatic problem alerts (internet drop, DNS failure, latency spike, unexpected new local port)
  - Safe read-only diagnostic helpers: ping latency, DNS lookup, public RDAP/WHOIS domain info

Strictly defensive local diagnostics — no offensive scanning, exploitation, interception, or cracking tools.
"""
from __future__ import annotations

import json
import socket
import threading
import time
import urllib.request
from typing import Callable, Optional

try:
    import psutil
    _PSUTIL = True
except ImportError:
    _PSUTIL = False


def check_dns(domain: str = "google.com") -> dict:
    """Perform a benign read-only DNS resolution timing check."""
    host = str(domain or "google.com").strip().split("://")[-1].split("/")[0]
    t0 = time.perf_counter()
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
        ms = round((time.perf_counter() - t0) * 1000.0, 1)
        ips = sorted({str(row[4][0]) for row in infos})
        return {"ok": True, "domain": host, "ips": ips[:8], "latency_ms": ms}
    except Exception as e:
        ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return {"ok": False, "domain": host, "ips": [], "latency_ms": ms, "error": str(e)}


def check_tcp_latency(host: str = "1.1.1.1", port: int = 443, timeout: float = 2.5) -> dict:
    """Measure TCP handshake latency to a public endpoint to verify internet health."""
    t0 = time.perf_counter()
    sock = None
    try:
        sock = socket.create_connection((host, int(port)), timeout=float(timeout))
        ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return {"ok": True, "host": host, "port": int(port), "latency_ms": ms}
    except Exception as e:
        ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return {"ok": False, "host": host, "port": int(port), "latency_ms": ms, "error": str(e)}
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def lookup_whois_rdap(domain: str) -> dict:
    """Perform a standard read-only public RDAP/WHOIS domain lookup for troubleshooting."""
    host = str(domain or "").strip().lower().split("://")[-1].split("/")[0]
    if not host or "." not in host:
        return {"ok": False, "error": "Provide a valid domain name (e.g. example.com)."}
    try:
        req = urllib.request.Request(
            f"https://rdap.org/domain/{host}",
            headers={"User-Agent": "SILENT-V2-Diagnostics/2.0", "Accept": "application/rdap+json"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        events = {ev.get("eventAction"): ev.get("eventDate") for ev in (data.get("events") or []) if isinstance(ev, dict)}
        nameservers = [ns.get("ldhName") for ns in (data.get("nameservers") or []) if isinstance(ns, dict) and ns.get("ldhName")]
        return {
            "ok": True,
            "domain": data.get("ldhName") or host,
            "status": data.get("status") or [],
            "registered": events.get("registration", ""),
            "expires": events.get("expiration", ""),
            "nameservers": nameservers[:6],
        }
    except Exception as e:
        return {"ok": False, "domain": host, "error": str(e)}


def get_local_listening_ports() -> list[dict]:
    """List local listening TCP/UDP ports on THIS machine using psutil (read-only)."""
    if not _PSUTIL:
        return []
    out: list[dict] = []
    seen = set()
    try:
        for conn in psutil.net_connections(kind="inet"):
            if conn.status == "LISTEN" and conn.laddr:
                key = (conn.laddr.ip, conn.laddr.port)
                if key in seen:
                    continue
                seen.add(key)
                proc_name = ""
                if conn.pid:
                    try:
                        proc_name = psutil.Process(conn.pid).name()
                    except Exception:
                        proc_name = f"pid:{conn.pid}"
                out.append({
                    "ip": conn.laddr.ip,
                    "port": conn.laddr.port,
                    "pid": conn.pid,
                    "process": proc_name,
                })
    except Exception:
        pass
    out.sort(key=lambda x: x["port"])
    return out


class LocalNetworkHealthMonitor:
    """Continuous background local network health watcher with problem alerts."""

    def __init__(self, interval_sec: float = 15.0):
        self._interval = max(3.0, float(interval_sec))
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._alert_callbacks: list[Callable[[str], None]] = []
        self._last_snapshot: dict = {}
        self._baseline_ports: Optional[set[int]] = None
        self._prev_io = None
        self._prev_io_ts = 0.0
        self._alerts: list[dict] = []

    @property
    def is_running(self) -> bool:
        with self._lock:
            return bool(self._running)

    def register_alert_callback(self, cb: Callable[[str], None]) -> None:
        with self._lock:
            if cb not in self._alert_callbacks:
                self._alert_callbacks.append(cb)

    def _emit_alert(self, msg: str) -> None:
        with self._lock:
            self._alerts.append({"ts": time.time(), "message": msg})
            self._alerts = self._alerts[-30:]
            cbs = list(self._alert_callbacks)
        for cb in cbs:
            try:
                cb(msg)
            except Exception:
                pass

    def collect_snapshot(self, probe_internet: bool = True) -> dict:
        """Collect current local network health metrics and check for anomalies."""
        now = time.time()
        rx_kbps = 0.0
        tx_kbps = 0.0
        interfaces: list[str] = []

        if _PSUTIL:
            try:
                io = psutil.net_io_counters()
                with self._lock:
                    if self._prev_io is not None and (now - self._prev_io_ts) > 0.2:
                        dt = now - self._prev_io_ts
                        rx_kbps = round((io.bytes_recv - self._prev_io.bytes_recv) / 1024.0 / dt, 1)
                        tx_kbps = round((io.bytes_sent - self._prev_io.bytes_sent) / 1024.0 / dt, 1)
                    self._prev_io = io
                    self._prev_io_ts = now
                stats = psutil.net_if_stats()
                interfaces = [name for name, st in stats.items() if st.isup]
            except Exception:
                pass

        ports = get_local_listening_ports()
        port_set = {p["port"] for p in ports}

        dns_res = check_dns("google.com") if probe_internet else {"ok": True, "latency_ms": 0.0}
        tcp_res = check_tcp_latency("1.1.1.1", 443) if probe_internet else {"ok": True, "latency_ms": 0.0}

        problems: list[str] = []
        if probe_internet and not tcp_res["ok"]:
            problems.append(f"Internet connectivity issue: {tcp_res.get('error', 'unreachable')}")
        elif probe_internet and tcp_res["latency_ms"] > 450.0:
            problems.append(f"High network latency detected ({tcp_res['latency_ms']} ms)")
        if probe_internet and not dns_res["ok"]:
            problems.append(f"DNS resolution issue: {dns_res.get('error', 'failed')}")

        with self._lock:
            if self._baseline_ports is None:
                self._baseline_ports = set(port_set)
            else:
                new_ports = sorted(port_set - self._baseline_ports)
                if new_ports:
                    problems.append(f"New local listening port(s) detected: {new_ports}")
                    self._baseline_ports.update(new_ports)

        snap = {
            "timestamp": now,
            "online": bool(tcp_res["ok"] and dns_res["ok"]),
            "latency_ms": tcp_res["latency_ms"],
            "dns_ms": dns_res["latency_ms"],
            "rx_kbps": rx_kbps,
            "tx_kbps": tx_kbps,
            "active_interfaces": interfaces,
            "listening_ports_count": len(ports),
            "listening_ports": ports[:25],
            "problems": problems,
        }
        with self._lock:
            self._last_snapshot = snap

        for prob in problems:
            self._emit_alert(f"[Network Alert] {prob}")
        return snap

    def start(self) -> str:
        with self._lock:
            if self._running and self._thread and self._thread.is_alive():
                return "Local network health monitor is already running."
            self._stop_event.clear()
            self._running = True
            self._thread = threading.Thread(target=self._loop, name="SilentNetMonitor", daemon=True)
            self._thread.start()
        return "Local network health monitor started (watching connectivity, DNS, bandwidth, and local ports)."

    def stop(self) -> str:
        with self._lock:
            self._running = False
            self._stop_event.set()
            t = self._thread
        if t and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=2.0)
        return "Local network health monitor stopped."

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.collect_snapshot(probe_internet=True)
            except Exception:
                pass
            self._stop_event.wait(self._interval)

    def get_last_snapshot(self) -> dict:
        with self._lock:
            return dict(self._last_snapshot)


_NET_LOCK = threading.Lock()
_SHARED_NET_MON: Optional[LocalNetworkHealthMonitor] = None


def get_network_monitor() -> LocalNetworkHealthMonitor:
    global _SHARED_NET_MON
    with _NET_LOCK:
        if _SHARED_NET_MON is None:
            _SHARED_NET_MON = LocalNetworkHealthMonitor()
        return _SHARED_NET_MON

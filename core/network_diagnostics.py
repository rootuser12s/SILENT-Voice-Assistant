"""Actionable Gemini/network diagnostics and adaptive dual-stack resolution.

SILENT never hardcodes an IP address or forces IPv4. When Windows has both
address families but one has no working route, a short TCP probe helps the
Gemini Live WebSocket try a reachable family first. If probing cannot decide,
normal OS DNS results are preserved.
"""
from __future__ import annotations


def explain_connection_error(error: object) -> str:
    text = str(error or "").strip()
    low = text.lower()
    if any(x in low for x in ("api key not valid", "invalid api key", "unauthorized", "401")):
        return "Gemini rejected the API key. Recheck the key in SILENT V2 settings and Google AI Studio."
    if any(x in low for x in ("quota", "resource_exhausted", "429", "rate limit")):
        return "Gemini API quota/rate limit was reached. Check AI Studio usage and retry after the limit resets."
    if any(x in low for x in ("getaddrinfo", "name or service not known", "nodename nor servname", "dns", "name resolution")):
        return "DNS lookup failed. Check internet access, DNS settings, and whether the network blocks Google API domains."
    if any(x in low for x in ("certificate verify failed", "sslerror", "tls", "certificate")):
        return "TLS/certificate validation failed. Check system date/time, antivirus HTTPS inspection, proxy, and certificates. Do not disable certificate verification."
    if any(x in low for x in ("timed out", "timeout", "winerror 10060", "deadline exceeded")):
        return "Connection timed out. Check internet stability, firewall/proxy rules, and access to generativelanguage.googleapis.com. A VPN is not automatically required."
    if any(x in low for x in ("connection refused", "winerror 10061", "connection reset", "network is unreachable", "cannot connect")):
        return "The connection was refused/reset or the network is unreachable. Check internet, firewall/proxy settings, and Google API availability."
    if any(x in low for x in ("403", "permission_denied", "permission denied")):
        return "Google returned 403/permission denied. Check API enablement, project restrictions, model access, and billing/quota settings."
    if not text:
        return "The connection ended without an error detail. Check internet access and the SILENT V2 diagnostic log."
    return f"Gemini connection failed ({text[:240]}). Check API key/model access, internet, and firewall/proxy settings; a VPN is not assumed."


def is_connection_error(error: object) -> bool:
    """Recognize common socket, DNS, TLS, and timeout failures on Windows."""
    text = f"{type(error).__name__} {error}".lower()
    markers = (
        "timeout", "timed out", "deadline exceeded", "getaddrinfo",
        "name resolution", "dns", "connectionrefused", "connection refused",
        "connection reset", "network is unreachable", "winerror 10060",
        "winerror 10061", "winerror 11001", "sslerror", "certificate verify failed",
        "cannot connect", "connection aborted",
    )
    return any(marker in text for marker in markers)


def _order_by_reachable_family(records, reachable_families):
    """Pure helper: if one family is reachable, put it first and drop dead routes."""
    reachable_families = set(reachable_families)
    if len(reachable_families) != 1:
        return list(records)
    family = next(iter(reachable_families))
    preferred = [row for row in records if row[0] == family]
    return preferred or list(records)


def configure_dual_stack_for_gemini(probe_timeout: float = 0.25) -> bool:
    """Adapt Gemini hostname resolution to whichever IP family currently works.

    This is deliberately scoped to generativelanguage.googleapis.com. It never
    hardcodes Google IPs, never globally disables IPv6, and leaves the OS's
    normal resolver results intact if a reachability probe cannot decide.
    The result is cached briefly and refreshed so network changes are noticed.
    """
    import socket
    import time

    if getattr(socket, "_silent_gemini_dual_stack_configured", False):
        return False

    original_getaddrinfo = socket.getaddrinfo
    target = "generativelanguage.googleapis.com"
    cache = {"checked_at": 0.0, "family": None}

    def _probe_family(records, family):
        tried = 0
        for row in records:
            if row[0] != family:
                continue
            tried += 1
            af, socktype, proto, _canon, sockaddr = row
            sock = None
            try:
                sock = socket.socket(af, socktype or socket.SOCK_STREAM, proto)
                sock.settimeout(max(0.1, float(probe_timeout)))
                if sock.connect_ex(sockaddr) == 0:
                    return True
            except (OSError, ValueError, TypeError):
                pass
            finally:
                if sock is not None:
                    try:
                        sock.close()
                    except Exception:
                        pass
            # Keep startup bounded even when DNS returns many unreachable IPs.
            if tried >= 3:
                break
        return False

    def _getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        normalized = host.decode(errors="ignore") if isinstance(host, bytes) else str(host)
        if normalized.rstrip(".").lower() != target or family not in (0, socket.AF_UNSPEC):
            return original_getaddrinfo(host, port, family, type, proto, flags)

        records = original_getaddrinfo(host, port, family, type, proto, flags)
        now = time.monotonic()
        if now - cache["checked_at"] >= 20.0:
            cache["checked_at"] = now
            reachable = set()
            for fam in (socket.AF_INET6, socket.AF_INET):
                if any(row[0] == fam for row in records) and _probe_family(records, fam):
                    reachable.add(fam)
            cache["family"] = next(iter(reachable)) if len(reachable) == 1 else None

        selected = cache["family"]
        if selected is not None:
            preferred = [row for row in records if row[0] == selected]
            if preferred:
                return preferred
        return records

    socket.getaddrinfo = _getaddrinfo
    socket._silent_gemini_dual_stack_configured = True
    return True

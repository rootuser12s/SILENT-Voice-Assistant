"""
actions/network_diagnostics_tool.py — Defensive Local Network Health & Read-Only Diagnostics Tool.

Auto-discovered by core/action_loader.py. Strictly defensive local diagnostics and
standard troubleshooting (health_report, start_monitor, stop_monitor, ping, dns_lookup,
whois, local_ports). No offensive scanning, interception, or cracking tools.
"""
from __future__ import annotations

import json
from core.network_monitor import (
    check_dns,
    check_tcp_latency,
    get_local_listening_ports,
    get_network_monitor,
    lookup_whois_rdap,
)


def network_diagnostics(parameters: dict, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = str(params.get("action", "health_report")).lower().strip()
    mon = get_network_monitor()

    if action == "start_monitor":
        if player and hasattr(player, "write_log"):
            mon.register_alert_callback(lambda msg: player.write_log(msg))
        return mon.start()

    if action == "stop_monitor":
        return mon.stop()

    if action == "health_report":
        snap = mon.collect_snapshot(probe_internet=True)
        status = "ONLINE" if snap["online"] else "OFFLINE / ISSUE"
        probs = "; ".join(snap["problems"]) if snap["problems"] else "No anomalies detected"
        return (
            f"Network Status: {status} | Latency: {snap['latency_ms']} ms | DNS: {snap['dns_ms']} ms | "
            f"Down: {snap['rx_kbps']} KB/s | Up: {snap['tx_kbps']} KB/s | "
            f"Interfaces: {', '.join(snap['active_interfaces']) or 'unknown'} | "
            f"Local listening ports: {snap['listening_ports_count']} | Health: {probs}"
        )

    if action == "ping":
        host = str(params.get("host") or "1.1.1.1").strip()
        port = int(params.get("port", 443))
        res = check_tcp_latency(host, port)
        return (
            f"Reachable: {res['host']}:{res['port']} ({res['latency_ms']} ms)"
            if res["ok"] else f"Unreachable: {res['host']}:{res['port']} ({res.get('error', 'timeout')})"
        )

    if action == "dns_lookup":
        domain = str(params.get("domain") or params.get("host") or "google.com").strip()
        res = check_dns(domain)
        return (
            f"DNS {res['domain']} -> {', '.join(res['ips'])} ({res['latency_ms']} ms)"
            if res["ok"] else f"DNS lookup failed for {res['domain']}: {res.get('error')}"
        )

    if action == "whois":
        domain = str(params.get("domain") or params.get("host") or "").strip()
        res = lookup_whois_rdap(domain)
        if not res.get("ok"):
            return f"WHOIS/RDAP failed: {res.get('error')}"
        return json.dumps(res, ensure_ascii=False)

    if action == "local_ports":
        ports = get_local_listening_ports()
        if not ports:
            return "No local listening ports reported (or insufficient permissions)."
        lines = [f"{p['ip']}:{p['port']} ({p['process'] or 'unknown'})" for p in ports[:25]]
        return "Local listening ports:\n" + "\n".join(lines)

    return f"Unknown network_diagnostics action: '{action}'"


TOOL = {
    "name": "network_diagnostics",
    "description": (
        "Defensive local network health monitoring and read-only diagnostics: "
        "check internet/DNS/latency/bandwidth, monitor for local network anomalies, "
        "inspect this machine's listening ports, or run read-only ping, DNS, and public WHOIS lookups."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "health_report | start_monitor | stop_monitor | ping | dns_lookup | whois | local_ports",
            },
            "host": {"type": "STRING", "description": "Hostname or IP for ping / dns_lookup"},
            "domain": {"type": "STRING", "description": "Domain name for dns_lookup or public whois"},
            "port": {"type": "INTEGER", "description": "TCP port for ping latency check (default: 443)"},
        },
        "required": ["action"],
    },
    "handler": network_diagnostics,
}

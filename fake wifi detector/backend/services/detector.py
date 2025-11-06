from typing import Dict, Any, Tuple, List
import re
import socket
import ssl
from datetime import datetime


def _is_open_network(auth: str | None) -> bool:
    if not auth:
        return True
    lowered = auth.lower()
    return any(keyword in lowered for keyword in ["open", "none"]) and not any(
        secure in lowered for secure in ["wpa", "wpa2", "wpa3", "sae", "802.1x"]
    )


def _looks_suspicious_ssid(ssid: str | None) -> bool:
    if not ssid:
        return False
    lowered = ssid.lower()
    patterns = [
        r"free\s*wifi",
        r"airport\s*wifi",
        r"public\s*hotspot",
        r"xfinitywifi",
        r"\bguest\b",
        r"default",
        r"admin",
        r"setup",
        r"wifi\d+",
        r"wireless",
        r"(coffee|cafe|restaurant|hotel|motel)\s*wifi",
    ]
    return any(re.search(pat, lowered) for pat in patterns)


def _check_evil_twin_risk(wifi_info: Dict[str, Any]) -> Tuple[int, List[str]]:
    score = 0
    findings = []
    
    # Check for multiple networks with same SSID but different security
    if "available_networks" in wifi_info:
        ssid_map = {}
        for net in wifi_info["available_networks"]:
            ssid = net.get("ssid")
            if ssid:
                if ssid not in ssid_map:
                    ssid_map[ssid] = []
                ssid_map[ssid].append(net)
        
        for ssid, networks in ssid_map.items():
            if len(networks) > 1:
                auths = set(net.get("authentication", "").lower() for net in networks)
                if len(auths) > 1:
                    score += 40
                    findings.append(f"Multiple networks with SSID '{ssid}' using different security types - possible evil twin attack")
                    
                # Check for unusually strong signals
                signals = [net.get("signal", 0) for net in networks]
                if any(s > 90 for s in signals):
                    score += 20
                    findings.append(f"Unusually strong signal for one of the '{ssid}' networks - possible rogue access point")


def _dns_hijack_probe(timeout_seconds: float = 2.0) -> bool:
    # Try to resolve a nonsense domain; if it resolves, a captive portal/DNS hijack may exist
    try:
        socket.setdefaulttimeout(timeout_seconds)
        socket.gethostbyname("nonexistent-domain-probe-xyz-123.example.test")
        return True
    except Exception:
        return False


def _https_interception_probe(timeout_seconds: float = 3.0) -> bool:
    # Try a TLS connection to a known good site and verify the certificate chain
    host = "www.google.com"
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, 443), timeout=timeout_seconds) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                _ = ssock.getpeercert()
        return False
    except Exception:
        # Failure can be network or interception; we flag as suspicious but low weight separately in scoring
        return True


def assess_risk(wifi_info: Dict[str, Any]) -> Tuple[int, List[str]]:
    score = 0
    findings: List[str] = []

    # Base checks for current network
    if not wifi_info.get("is_connected"):
        findings.append("Not connected to Wi‑Fi")
        return 0, findings

    ssid = wifi_info.get("ssid")
    auth = wifi_info.get("authentication")
    signal = wifi_info.get("signal")
    
    # Check current network security
    if _is_open_network(auth):
        score += 50
        findings.append("⚠️ Connected to an open/unencrypted network")

    if _looks_suspicious_ssid(ssid):
        score += 15
        findings.append("⚠️ Connected to a network with suspicious name pattern")

    if signal is not None and signal > 90:
        score += 5
        findings.append("⚠️ Unusually strong signal (could be rogue AP close by)")

    # Check for evil twin attacks and suspicious networks
    evil_twin_score, evil_twin_findings = _check_evil_twin_risk(wifi_info)
    score += evil_twin_score
    findings.extend(evil_twin_findings)

    # Network behavior checks
    if _dns_hijack_probe():
        score += 20
        findings.append("🚨 DNS hijack/captive portal detected")

    if _https_interception_probe():
        score += 10
        findings.append("🚨 HTTPS interception detected")

    # Additional checks for available networks
    if "available_networks" in wifi_info:
        open_networks = sum(1 for net in wifi_info["available_networks"] 
                          if _is_open_network(net.get("authentication")))
        if open_networks > 2:
            score += 10
            findings.append(f"⚠️ Multiple ({open_networks}) open networks detected in range")
        
        # Check for common default SSIDs
        suspicious_networks = sum(1 for net in wifi_info["available_networks"] 
                                if _looks_suspicious_ssid(net.get("ssid")))
        if suspicious_networks > 1:
            score += 5
            findings.append(f"⚠️ Multiple ({suspicious_networks}) networks with suspicious names detected")

    # Clamp score 0..100
    score = max(0, min(100, score))
    
    # Add risk level summary
    if score >= 80:
        findings.insert(0, "🚨 CRITICAL RISK - Multiple serious security issues detected")
    elif score >= 50:
        findings.insert(0, "⚠️ HIGH RISK - Significant security concerns identified")
    elif score >= 30:
        findings.insert(0, "⚠️ MODERATE RISK - Some security issues present")
    elif score > 0:
        findings.insert(0, "ℹ️ LOW RISK - Minor security concerns detected")
    else:
        findings.insert(0, "✅ SECURE - No immediate security concerns")

    return score, findings



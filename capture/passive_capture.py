#!/usr/bin/env python3
"""
passive_capture.py — Passive network metadata capture for messaging app traffic.

DISCLAIMER: This script may only be run on network interfaces and devices you
own and control. Do NOT use on networks or devices without explicit authorisation.
All captured data is for authorised security research only.

Usage:
    sudo python3 passive_capture.py --iface en0 --duration 60 --output ../data/raw/session.json
"""

import argparse
import json
import time
import hashlib
import datetime
import sys

# Messaging app server fingerprints
MESSAGING_DOMAINS = {
    "whatsapp": [
        "whatsapp.net", "whatsapp.com", "wa.me",
        "mmg.whatsapp.net", "media.whatsapp.net",
    ],
    "messenger": [
        "facebook.com", "fbcdn.net", "fb.com",
        "messenger.com", "edge-chat.facebook.com",
    ],
    "telegram": [
        "telegram.org", "t.me", "telegra.ph",
        "web.telegram.org", "core.telegram.org",
    ],
    "signal": [
        "signal.org", "cdn2.signal.org",
        "storage.signal.org", "updates.signal.org",
    ],
    "imessage": [
        "imessage.apple.com", "ess.apple.com",
        "push.apple.com", "courier.push.apple.com",
        " identity.apple.com",
    ],
    "rcs": [
        "googleapis.com", "jibe.google.com",
        "rcsbusiness.googleapis.com", "mtalk.google.com",
    ],
}

KNOWN_PORTS = {
    443: "HTTPS/TLS",
    80:  "HTTP",
    5222: "XMPP",
    5228: "Android Push (GCM)",
    4244: "WhatsApp",
    5223: "APNS (iMessage)",
}


def classify_domain(domain: str) -> str:
    """Return app name for a domain, or 'unknown'."""
    domain = domain.lower()
    for app, patterns in MESSAGING_DOMAINS.items():
        for pat in patterns:
            if pat in domain:
                return app
    return "unknown"


def hash_ip(ip: str) -> str:
    """SHA-256 hash an IP address for privacy."""
    return hashlib.sha256(ip.encode()).hexdigest()[:16]


def run_capture(iface: str, duration: int, output_path: str) -> None:
    try:
        import scapy.all as scapy
    except ImportError:
        print("[ERROR] scapy not installed. Run: pip install scapy")
        sys.exit(1)

    sessions: list[dict] = []
    start_time = time.time()

    print(f"[*] Capturing on {iface} for {duration}s ...")
    print("[*] DISCLAIMER: Only capture on devices/networks you own.\n")

    def process_packet(pkt):
        if time.time() - start_time > duration:
            return

        record: dict = {
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "src_ip_hash": None,
            "dst_ip_hash": None,
            "dst_port": None,
            "protocol": None,
            "packet_size": len(pkt),
            "tls_sni": None,
            "dns_query": None,
            "app_name": "unknown",
        }

        # IP layer
        if pkt.haslayer(scapy.IP):
            record["src_ip_hash"] = hash_ip(pkt[scapy.IP].src)
            record["dst_ip_hash"] = hash_ip(pkt[scapy.IP].dst)

        # TCP/UDP
        if pkt.haslayer(scapy.TCP):
            record["dst_port"] = pkt[scapy.TCP].dport
            record["protocol"] = KNOWN_PORTS.get(pkt[scapy.TCP].dport, "TCP")
        elif pkt.haslayer(scapy.UDP):
            record["dst_port"] = pkt[scapy.UDP].dport
            record["protocol"] = "UDP"

        # DNS query
        if pkt.haslayer(scapy.DNSQR):
            qname = pkt[scapy.DNSQR].qname.decode(errors="ignore").rstrip(".")
            record["dns_query"] = qname
            record["app_name"] = classify_domain(qname)

        # TLS SNI (ClientHello, content type 22, handshake type 1)
        if pkt.haslayer(scapy.Raw):
            raw = bytes(pkt[scapy.Raw])
            if len(raw) > 5 and raw[0] == 0x16 and raw[5] == 0x01:
                # Parse SNI from TLS ClientHello
                sni = _extract_sni(raw)
                if sni:
                    record["tls_sni"] = sni
                    record["app_name"] = classify_domain(sni)

        if record["app_name"] != "unknown" or record["dns_query"]:
            sessions.append(record)

    def _extract_sni(data: bytes) -> str | None:
        """Minimal TLS SNI extractor from raw ClientHello bytes."""
        try:
            pos = 43
            if len(data) <= pos:
                return None
            session_id_len = data[pos]
            pos += 1 + session_id_len
            cipher_len = int.from_bytes(data[pos:pos+2], "big")
            pos += 2 + cipher_len
            comp_len = data[pos]
            pos += 1 + comp_len
            ext_len = int.from_bytes(data[pos:pos+2], "big")
            pos += 2
            end = pos + ext_len
            while pos < end:
                ext_type = int.from_bytes(data[pos:pos+2], "big")
                ext_size = int.from_bytes(data[pos+2:pos+4], "big")
                pos += 4
                if ext_type == 0:  # SNI extension
                    sni_len = int.from_bytes(data[pos+3:pos+5], "big")
                    return data[pos+5:pos+5+sni_len].decode(errors="ignore")
                pos += ext_size
        except Exception:
            return None

    try:
        scapy.sniff(iface=iface, prn=process_packet, timeout=duration, store=False)
    except PermissionError:
        print("[ERROR] Permission denied. Run with sudo.")
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] Capture failed: {e}")
        sys.exit(1)

    output = {
        "capture_metadata": {
            "interface": iface,
            "duration_s": duration,
            "start_time": datetime.datetime.utcfromtimestamp(start_time).isoformat(),
            "total_packets": len(sessions),
            "disclaimer": "SYNTHETIC/RESEARCH ONLY - All IPs hashed for privacy",
        },
        "sessions": sessions,
    }

    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"[+] Captured {len(sessions)} relevant packets → {output_path}")
    app_counts = {}
    for s in sessions:
        app_counts[s["app_name"]] = app_counts.get(s["app_name"], 0) + 1
    for app, count in sorted(app_counts.items(), key=lambda x: -x[1]):
        print(f"    {app:20s}: {count} packets")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Passive messaging metadata capture")
    parser.add_argument("--iface", default="en0", help="Network interface (default: en0)")
    parser.add_argument("--duration", type=int, default=60, help="Capture duration in seconds")
    parser.add_argument("--output", default="../data/raw/session.json", help="Output JSON path")
    args = parser.parse_args()

    run_capture(args.iface, args.duration, args.output)

#!/usr/bin/env python3
"""
metadata_extractor.py — Extract structured metadata from PCAP files.

DISCLAIMER: Only analyse PCAP files captured on devices/networks you own.
This tool is for authorised security research only.

Usage:
    python3 metadata_extractor.py --pcap ../data/raw/capture.pcap \
        --output ../data/processed/extracted_metadata.csv
"""

import argparse
import csv
import sys
import os
import hashlib
import datetime

OUTPUT_DISCLAIMER = "# SYNTHETIC - FOR RESEARCH PURPOSES ONLY\n"

MESSAGING_SERVER_PATTERNS = {
    "whatsapp":  ["whatsapp.net", "whatsapp.com", "wa.me"],
    "messenger": ["facebook.com", "fbcdn.net", "messenger.com"],
    "telegram":  ["telegram.org", "t.me"],
    "signal":    ["signal.org", "cdn2.signal.org"],
    "imessage":  ["apple.com", "icloud.com"],
    "rcs":       ["googleapis.com", "google.com", "jibe.google.com"],
}

FIELDNAMES = [
    "timestamp", "app_name", "server_domain", "server_ip",
    "country", "protocol", "packet_size", "tls_sni", "dns_query",
]


def classify_domain(domain: str) -> str:
    domain = domain.lower()
    for app, patterns in MESSAGING_SERVER_PATTERNS.items():
        if any(pat in domain for pat in patterns):
            return app
    return "unknown"


def pseudo_country_from_ip(ip: str) -> str:
    """Heuristic country mapping from IP first octet for known CDN ranges."""
    try:
        first = int(ip.split(".")[0])
    except (ValueError, IndexError):
        return "Unknown"
    mapping = {
        (1, 50): "IN",
        (51, 100): "US",
        (101, 150): "EU",
        (151, 200): "SG",
        (201, 255): "US",
    }
    for (lo, hi), country in mapping.items():
        if lo <= first <= hi:
            return country
    return "Unknown"


def extract_from_pcap(pcap_path: str) -> list[dict]:
    """Parse a PCAP file and extract messaging metadata records."""
    try:
        import dpkt
    except ImportError:
        print("[WARN] dpkt not installed; falling back to pyshark.")
        return extract_from_pcap_pyshark(pcap_path)

    records = []
    try:
        with open(pcap_path, "rb") as f:
            pcap = dpkt.pcap.Reader(f)
            for ts, buf in pcap:
                record = _process_packet_dpkt(ts, buf)
                if record:
                    records.append(record)
    except FileNotFoundError:
        print(f"[ERROR] PCAP file not found: {pcap_path}")
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] Failed to parse PCAP: {e}")
        sys.exit(1)

    return records


def _process_packet_dpkt(ts: float, buf: bytes) -> dict | None:
    try:
        import dpkt
        eth = dpkt.ethernet.Ethernet(buf)
        if not isinstance(eth.data, dpkt.ip.IP):
            return None
        ip = eth.data
        dst_ip = ".".join(str(b) for b in ip.dst)

        record = {
            "timestamp": datetime.datetime.utcfromtimestamp(ts).isoformat(),
            "app_name": "unknown",
            "server_domain": "",
            "server_ip": dst_ip,
            "country": pseudo_country_from_ip(dst_ip),
            "protocol": "IP",
            "packet_size": len(buf),
            "tls_sni": "",
            "dns_query": "",
        }

        if isinstance(ip.data, dpkt.tcp.TCP):
            tcp = ip.data
            record["protocol"] = f"TCP/{tcp.dport}"
            # TLS SNI
            if tcp.dport == 443 and len(tcp.data) > 5:
                sni = _parse_tls_sni(bytes(tcp.data))
                if sni:
                    record["tls_sni"] = sni
                    record["server_domain"] = sni
                    record["app_name"] = classify_domain(sni)

        elif isinstance(ip.data, dpkt.udp.UDP):
            udp = ip.data
            record["protocol"] = "UDP"
            # DNS
            if udp.dport == 53:
                try:
                    dns = dpkt.dns.DNS(udp.data)
                    if dns.qd:
                        qname = dns.qd[0].name
                        record["dns_query"] = qname
                        record["server_domain"] = qname
                        record["app_name"] = classify_domain(qname)
                except Exception:
                    pass

        return record if record["app_name"] != "unknown" else None

    except Exception:
        return None


def _parse_tls_sni(data: bytes) -> str | None:
    """Extract SNI hostname from TLS ClientHello."""
    try:
        if data[0] != 0x16 or data[5] != 0x01:
            return None
        pos = 43
        session_id_len = data[pos]
        pos += 1 + session_id_len
        cipher_len = int.from_bytes(data[pos:pos+2], "big")
        pos += 2 + cipher_len
        comp_len = data[pos]
        pos += 1 + comp_len
        ext_total = int.from_bytes(data[pos:pos+2], "big")
        pos += 2
        end = pos + ext_total
        while pos < end and pos + 4 <= len(data):
            ext_type = int.from_bytes(data[pos:pos+2], "big")
            ext_len  = int.from_bytes(data[pos+2:pos+4], "big")
            pos += 4
            if ext_type == 0 and pos + 5 <= len(data):
                sni_len = int.from_bytes(data[pos+3:pos+5], "big")
                return data[pos+5:pos+5+sni_len].decode(errors="ignore")
            pos += ext_len
    except Exception:
        return None


def extract_from_pcap_pyshark(pcap_path: str) -> list[dict]:
    """Fallback extractor using pyshark/tshark."""
    try:
        import pyshark
    except ImportError:
        print("[ERROR] Neither dpkt nor pyshark available. Install one.")
        sys.exit(1)

    records = []
    cap = pyshark.FileCapture(pcap_path, display_filter="dns or tls")
    for pkt in cap:
        try:
            record = {
                "timestamp": str(pkt.sniff_time),
                "app_name": "unknown",
                "server_domain": "",
                "server_ip": getattr(pkt.ip, "dst", ""),
                "country": "",
                "protocol": pkt.transport_layer or "?",
                "packet_size": int(pkt.length),
                "tls_sni": "",
                "dns_query": "",
            }
            if hasattr(pkt, "dns") and hasattr(pkt.dns, "qry_name"):
                qname = pkt.dns.qry_name
                record["dns_query"] = qname
                record["server_domain"] = qname
                record["app_name"] = classify_domain(qname)
            elif hasattr(pkt, "tls") and hasattr(pkt.tls, "handshake_extensions_server_name"):
                sni = pkt.tls.handshake_extensions_server_name
                record["tls_sni"] = sni
                record["server_domain"] = sni
                record["app_name"] = classify_domain(sni)

            if record["app_name"] != "unknown":
                records.append(record)
        except Exception:
            continue
    cap.close()
    return records


def write_csv(records: list[dict], output_path: str) -> None:
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", newline="") as f:
        f.write(OUTPUT_DISCLAIMER)
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        for r in records:
            writer.writerow({k: r.get(k, "") for k in FIELDNAMES})
    print(f"[+] Wrote {len(records)} records to {output_path}")


def print_summary(records: list[dict]) -> None:
    from collections import Counter
    apps = Counter(r["app_name"] for r in records)
    print(f"\n[Summary] Total records: {len(records)}")
    for app, count in apps.most_common():
        print(f"  {app:20s}: {count}")
    sni_count = sum(1 for r in records if r.get("tls_sni"))
    dns_count = sum(1 for r in records if r.get("dns_query"))
    print(f"  TLS SNI fields:      {sni_count}")
    print(f"  DNS query fields:    {dns_count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract metadata from PCAP files (research only)")
    parser.add_argument("--pcap", required=True, help="Path to input PCAP file")
    parser.add_argument("--output", default="../data/processed/extracted_metadata.csv",
                        help="Output CSV path")
    args = parser.parse_args()

    print(f"[*] Extracting metadata from {args.pcap}")
    print("[*] DISCLAIMER: Only analyse PCAPs from devices you own.\n")

    records = extract_from_pcap(args.pcap)
    print_summary(records)
    write_csv(records, args.output)

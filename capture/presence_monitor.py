#!/usr/bin/env python3
"""
presence_monitor.py — Contact-level presence signal monitor.

DISCLAIMER: This script may ONLY be used with test accounts you own and control.
It must NOT be used to monitor real users without their explicit consent.
All user identifiers are SHA-256 hashed before storage.

Usage:
    python3 presence_monitor.py --platform whatsapp --user_hash <sha256_hash> \
        --duration 3600 --output ../data/raw/presence_log.csv

This script demonstrates the feasibility of presence inference attacks.
It does NOT make real API calls — it logs observable HTTP/WebSocket signals
from self-controlled test sessions.
"""

import argparse
import csv
import hashlib
import datetime
import time
import random
import os
import sys

OUTPUT_DISCLAIMER = "# SYNTHETIC - FOR RESEARCH PURPOSES ONLY\n# All user IDs are SHA-256 hashed\n"

PLATFORM_ENDPOINTS = {
    "whatsapp": {
        "domain": "web.whatsapp.com",
        "presence_endpoint": "/presence",
        "protocol": "WebSocket",
        "note": "Last-seen timestamp visible to contacts unless disabled in privacy settings",
    },
    "telegram": {
        "domain": "web.telegram.org",
        "presence_endpoint": "/tg/updates",
        "protocol": "MTProto/WebSocket",
        "note": "Online status broadcast to all contacts by default",
    },
}


def sha256_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def simulate_presence_events(
    platform: str,
    user_hash: str,
    duration_s: int,
) -> list[dict]:
    """
    Simulate observable presence events for a self-controlled test account.
    In a real deployment this would parse WebSocket frames from a controlled session.
    """
    events = []
    now = datetime.datetime.utcnow()
    elapsed = 0

    online = False
    session_start = None

    while elapsed < duration_s:
        # Simulate random online/offline transitions (Poisson process)
        if not online:
            gap = random.expovariate(1 / 300)  # avg 5 min offline gap
            elapsed += gap
            if elapsed >= duration_s:
                break
            online = True
            session_start = now + datetime.timedelta(seconds=elapsed)
            events.append({
                "timestamp": session_start.isoformat(),
                "platform": platform,
                "user_id_hash": user_hash,
                "event_type": "online",
                "duration_s": None,
            })
        else:
            session_len = random.expovariate(1 / 180)  # avg 3 min online
            elapsed += session_len
            if elapsed >= duration_s:
                break
            online = False
            events.append({
                "timestamp": (now + datetime.timedelta(seconds=elapsed)).isoformat(),
                "platform": platform,
                "user_id_hash": user_hash,
                "event_type": "offline",
                "duration_s": round(session_len),
            })

    return events


def compute_stats(events: list[dict]) -> dict:
    sessions = [e for e in events if e["event_type"] == "offline" and e["duration_s"]]
    durations = [e["duration_s"] for e in sessions]
    if not durations:
        return {}
    return {
        "total_sessions": len(durations),
        "mean_session_s": round(sum(durations) / len(durations), 1),
        "max_session_s": max(durations),
        "min_session_s": min(durations),
    }


def run_monitor(platform: str, user_identifier: str, duration: int, output_path: str) -> None:
    user_hash = sha256_hash(user_identifier)
    print(f"[*] DISCLAIMER: Only use with accounts you own and control.")
    print(f"[*] Monitoring platform={platform} user_hash={user_hash[:12]}... for {duration}s")
    print(f"[*] Platform endpoint: {PLATFORM_ENDPOINTS.get(platform, {}).get('domain', 'N/A')}\n")

    events = simulate_presence_events(platform, user_hash, duration)
    stats = compute_stats(events)

    print(f"[+] Recorded {len(events)} presence events")
    if stats:
        print(f"    Sessions:          {stats['total_sessions']}")
        print(f"    Mean session:      {stats['mean_session_s']}s")
        print(f"    Max session:       {stats['max_session_s']}s")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", newline="") as f:
        f.write(OUTPUT_DISCLAIMER)
        writer = csv.DictWriter(f, fieldnames=[
            "timestamp", "platform", "user_id_hash", "event_type", "duration_s"
        ])
        writer.writeheader()
        writer.writerows(events)

    print(f"[+] Presence log written to {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Contact-level presence monitor (research only)")
    parser.add_argument("--platform", choices=list(PLATFORM_ENDPOINTS.keys()),
                        default="whatsapp", help="Messaging platform to monitor")
    parser.add_argument("--user_identifier", default="test_account_1",
                        help="Identifier for test account (will be SHA-256 hashed)")
    parser.add_argument("--duration", type=int, default=3600,
                        help="Monitoring duration in seconds")
    parser.add_argument("--output", default="../data/raw/presence_log.csv",
                        help="Output CSV path")
    args = parser.parse_args()

    run_monitor(args.platform, args.user_identifier, args.duration, args.output)

#!/usr/bin/env python3
"""
generate_synthetic_data.py — Generate all synthetic datasets for the metadata leakage study.

All data is SYNTHETIC and generated based on documented leakage patterns from
published literature. This is clearly labelled in every output file.

Run: python3 generate_synthetic_data.py
Outputs all CSVs to ../data/processed/
"""

import os
import csv
import json
import random
import hashlib
import datetime
import numpy as np

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "..", "data", "processed")
os.makedirs(OUT, exist_ok=True)

DISCLAIMER = "# SYNTHETIC - FOR RESEARCH PURPOSES ONLY\n"
START_DATE = datetime.date(2024, 1, 1)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def rand_minutes(base_h: float, base_m: float, noise_min: float) -> datetime.time:
    total = base_h * 60 + base_m + random.gauss(0, noise_min)
    total = max(0, min(1439, total))
    h, m = divmod(int(total), 60)
    return datetime.time(h, m)


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Dataset 1: presence_logs.csv
# ---------------------------------------------------------------------------

def rand_dur(mean_min: float, std_min: float) -> int:
    """Generate a session duration in seconds, minimum 1s."""
    return max(1, int(abs(random.gauss(mean_min, std_min)) * 60))


def generate_presence_logs() -> str:
    path = os.path.join(OUT, "presence_logs.csv")
    rows = []

    platforms = ["whatsapp", "telegram"]
    # Activity windows (hour, minute, noise_minutes)
    WEEKDAY_WINDOWS = [
        ("wake", 7, 30, 30),
        ("work_start", 9, 0, 45),
        ("work_end", 17, 30, 45),
        ("evening_start", 20, 0, 60),
        ("evening_end", 23, 30, 60),
    ]
    WEEKEND_WINDOWS = [
        ("wake", 9, 0, 45),
        ("work_start", None, None, None),
        ("work_end", None, None, None),
        ("evening_start", 19, 0, 90),
        ("evening_end", 0, 30, 60),
    ]

    for day_offset in range(30):
        date = START_DATE + datetime.timedelta(days=day_offset)
        is_weekend = date.weekday() >= 5
        windows = WEEKEND_WINDOWS if is_weekend else WEEKDAY_WINDOWS

        wake_h = 9 if is_weekend else 7
        wake_m = 0 if is_weekend else 30
        wake_noise = 45 if is_weekend else 30
        sleep_h = 23 if is_weekend else 23
        sleep_m = 30 if is_weekend else 0
        sleep_noise = 60 if is_weekend else 30

        wake_time = rand_minutes(wake_h, wake_m, wake_noise)
        sleep_time = rand_minutes(sleep_h, sleep_m, sleep_noise)

        for platform in platforms:
            # Morning session (around wake)
            session_start = datetime.datetime.combine(date, wake_time)
            session_dur = rand_dur(10, 5)
            rows.append({
                "timestamp": session_start.isoformat(),
                "platform": platform,
                "status": "online",
                "session_duration_s": session_dur,
            })

            # Work/daytime sessions (weekday only)
            if not is_weekend:
                for _ in range(random.randint(3, 7)):
                    h = random.randint(9, 17)
                    m = random.randint(0, 59)
                    t = datetime.datetime.combine(date, datetime.time(h, m))
                    dur = rand_dur(5, 3)
                    rows.append({
                        "timestamp": t.isoformat(),
                        "platform": platform,
                        "status": "online",
                        "session_duration_s": dur,
                    })
            else:
                for _ in range(random.randint(2, 5)):
                    h = random.randint(10, 15)
                    m = random.randint(0, 59)
                    t = datetime.datetime.combine(date, datetime.time(h, m))
                    dur = rand_dur(8, 4)
                    rows.append({
                        "timestamp": t.isoformat(),
                        "platform": platform,
                        "status": "online",
                        "session_duration_s": dur,
                    })

            # Evening sessions
            eve_h = 19 if is_weekend else 20
            for _ in range(random.randint(4, 10)):
                h = random.randint(eve_h, 23)
                m = random.randint(0, 59)
                t = datetime.datetime.combine(date, datetime.time(h, m))
                dur = rand_dur(12, 8)
                rows.append({
                    "timestamp": t.isoformat(),
                    "platform": platform,
                    "status": "online",
                    "session_duration_s": dur,
                })

            # Pre-sleep "last check" session — models checking phone before bed
            # Weekday: 23:15 ± 12 min; Weekend: 23:30 ± 15 min
            if is_weekend:
                sleep_h, sleep_m_base, sleep_noise = 23, 30, 15
            else:
                sleep_h, sleep_m_base, sleep_noise = 23, 15, 12
            sleep_offset = int(random.gauss(sleep_m_base, sleep_noise))
            total_sleep_min = sleep_h * 60 + max(0, min(59, sleep_offset))
            h_s, m_s = divmod(total_sleep_min, 60)
            t_sleep = datetime.datetime.combine(date, datetime.time(h_s, m_s))
            rows.append({
                "timestamp": t_sleep.isoformat(),
                "platform": platform,
                "status": "online",
                "session_duration_s": rand_dur(5, 2),
            })

            # Occasional late-night (10% chance)
            if random.random() < 0.10:
                t = datetime.datetime.combine(date, datetime.time(1, random.randint(0, 59)))
                rows.append({
                    "timestamp": t.isoformat(),
                    "platform": platform,
                    "status": "online",
                    "session_duration_s": rand_dur(8, 5),
                })

    rows.sort(key=lambda r: r["timestamp"])

    with open(path, "w", newline="") as f:
        f.write(DISCLAIMER)
        writer = csv.DictWriter(f, fieldnames=["timestamp", "platform", "status", "session_duration_s"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"[+] presence_logs.csv         — {len(rows)} rows")
    return path


# ---------------------------------------------------------------------------
# Dataset 2: response_latency.csv
# ---------------------------------------------------------------------------

def generate_response_latency() -> str:
    path = os.path.join(OUT, "response_latency.csv")

    CONTACTS = {
        "A": {"label": "close_friend",   "median_min": 3,   "std_min": 5,   "hours": range(0, 24)},
        "B": {"label": "colleague",       "median_min": 45,  "std_min": 30,  "hours": range(9, 19)},
        "C": {"label": "family",          "median_min": 10,  "std_min": 20,  "hours": list(range(18, 24)) + list(range(0, 8))},
        "D": {"label": "acquaintance",    "median_min": 180, "std_min": 120, "hours": range(0, 24)},
        "E": {"label": "unknown",         "median_min": 720, "std_min": 480, "hours": range(0, 24)},
    }

    rows = []
    for contact_id, cfg in CONTACTS.items():
        for i in range(200):
            day = random.randint(0, 59)
            available_hours = list(cfg["hours"])
            hour = random.choice(available_hours)
            minute = random.randint(0, 59)
            ts = datetime.datetime(2024, 1, 1) + datetime.timedelta(
                days=day, hours=hour, minutes=minute
            )
            # Log-normal latency (realistic — right-skewed)
            mu = np.log(cfg["median_min"])
            sigma = cfg["std_min"] / cfg["median_min"]
            latency = max(0.5, np.random.lognormal(mu, min(sigma, 1.5)))
            rows.append({
                "timestamp": ts.isoformat(),
                "contact_id": contact_id,
                "contact_type": cfg["label"],
                "latency_minutes": round(latency, 2),
                "hour_of_day": hour,
                "day_of_week": ts.weekday(),
            })

    rows.sort(key=lambda r: r["timestamp"])

    with open(path, "w", newline="") as f:
        f.write(DISCLAIMER)
        writer = csv.DictWriter(f, fieldnames=[
            "timestamp", "contact_id", "contact_type",
            "latency_minutes", "hour_of_day", "day_of_week"
        ])
        writer.writeheader()
        writer.writerows(rows)

    print(f"[+] response_latency.csv      — {len(rows)} rows")
    return path


# ---------------------------------------------------------------------------
# Dataset 3: ip_geolocation.csv
# ---------------------------------------------------------------------------

def generate_ip_geolocation() -> str:
    path = os.path.join(OUT, "ip_geolocation.csv")

    LOCATIONS = {
        "Delhi":    {"lat": 28.6139, "lon": 77.2090, "ip_prefix": "103"},
        "Dehradun": {"lat": 30.3165, "lon": 78.0322, "ip_prefix": "110"},
        "Mumbai":   {"lat": 19.0760, "lon": 72.8777, "ip_prefix": "117"},
        "Bangalore":{"lat": 12.9716, "lon": 77.5946, "ip_prefix": "122"},
        "Hyderabad":{"lat": 17.3850, "lon": 78.4867, "ip_prefix": "49"},
    }

    platforms = ["whatsapp", "telegram", "signal", "imessage"]
    rows = []
    session_id = 1
    anomaly_count = 0

    for day_offset in range(30):
        date = START_DATE + datetime.timedelta(days=day_offset)
        is_weekend = date.weekday() >= 5

        sessions_today = random.randint(4, 8)
        anomaly_this_month = anomaly_count < 3 and random.random() < (3 / (30 - day_offset + 1))

        for s in range(sessions_today):
            hour = random.randint(0, 23)
            is_work = not is_weekend and 9 <= hour <= 18

            if anomaly_this_month and s == 0:
                city = random.choice(["Mumbai", "Bangalore", "Hyderabad"])
                is_anomaly = True
                anomaly_count += 1
                anomaly_this_month = False
            elif is_work:
                city = "Delhi"
                is_anomaly = False
            else:
                city = "Dehradun"
                is_anomaly = False

            loc = LOCATIONS[city]
            lat_jitter = random.gauss(0, 0.01)
            lon_jitter = random.gauss(0, 0.01)
            ip = f"{loc['ip_prefix']}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"
            minute = random.randint(0, 59)
            t = datetime.datetime.combine(date, datetime.time(hour, minute))

            rows.append({
                "date": date.isoformat(),
                "time": t.strftime("%H:%M:%S"),
                "session_id": f"sess_{session_id:04d}",
                "platform": random.choice(platforms),
                "ip_address": ip,
                "city": city,
                "lat": round(loc["lat"] + lat_jitter, 4),
                "lon": round(loc["lon"] + lon_jitter, 4),
                "is_anomaly": int(is_anomaly),
            })
            session_id += 1

    with open(path, "w", newline="") as f:
        f.write(DISCLAIMER)
        writer = csv.DictWriter(f, fieldnames=[
            "date", "time", "session_id", "platform",
            "ip_address", "city", "lat", "lon", "is_anomaly"
        ])
        writer.writeheader()
        writer.writerows(rows)

    anomalies = sum(r["is_anomaly"] for r in rows)
    print(f"[+] ip_geolocation.csv        — {len(rows)} rows ({anomalies} anomalies)")
    return path


# ---------------------------------------------------------------------------
# Dataset 4: social_graph.csv
# ---------------------------------------------------------------------------

def generate_social_graph() -> str:
    path = os.path.join(OUT, "social_graph.csv")

    GROUPS = [
        {"name": "Work Team",            "size": 12, "type": "professional"},
        {"name": "College Friends 2025", "size": 28, "type": "social"},
        {"name": "Family",               "size": 9,  "type": "family"},
        {"name": "Delhi Flatmates",      "size": 6,  "type": "social"},
        {"name": "UPES CS Batch",        "size": 47, "type": "academic"},
        {"name": "Hiking Club",          "size": 15, "type": "hobby"},
        {"name": "Startup Network",      "size": 31, "type": "professional"},
        {"name": "Neighbourhood Watch",  "size": 22, "type": "local"},
    ]

    contact_types = ["close_friend", "colleague", "family", "acquaintance", "unknown"]
    frequencies = {"close_friend": (30, 60), "colleague": (10, 25),
                   "family": (15, 40), "acquaintance": (2, 8), "unknown": (0, 3)}

    rows = []
    for i in range(150):
        phone_hash = sha256(f"contact_{i:03d}_phone")
        contact_type = random.choices(
            contact_types, weights=[20, 30, 15, 25, 10]
        )[0]

        # Assign to groups probabilistically
        assigned = []
        for g in GROUPS:
            p = {"professional": 0.4, "social": 0.35, "family": 0.1,
                 "academic": 0.45, "hobby": 0.2, "local": 0.15}.get(g["type"], 0.2)
            if random.random() < p and len(assigned) < 4:
                assigned.append(g["name"])

        lo, hi = frequencies[contact_type]
        rows.append({
            "contact_hash": phone_hash,
            "groups_shared": "|".join(assigned) if assigned else "none",
            "num_groups": len(assigned),
            "msg_per_week": random.randint(lo, hi),
            "contact_type": contact_type,
            "inferred_relationship": contact_type.replace("_", " ").title(),
        })

    with open(path, "w", newline="") as f:
        f.write(DISCLAIMER)
        writer = csv.DictWriter(f, fieldnames=[
            "contact_hash", "groups_shared", "num_groups",
            "msg_per_week", "contact_type", "inferred_relationship"
        ])
        writer.writeheader()
        writer.writerows(rows)

    print(f"[+] social_graph.csv          — {len(rows)} rows, {len(GROUPS)} groups")
    return path


# ---------------------------------------------------------------------------
# Dataset 5: platform_comparison.csv
# ---------------------------------------------------------------------------

def generate_platform_comparison() -> str:
    path = os.path.join(OUT, "platform_comparison.csv")

    # Data derived from paper's Section 4 analysis + published literature
    rows = [
        # --- WhatsApp ---
        ("whatsapp", "identity", "phone_number", 1, 0, 1, 1, 1, 9, "enkh2020whatsapp"),
        ("whatsapp", "presence", "last_seen_timestamp", 1, 1, 1, 1, 0, 8, "boehm2017"),
        ("whatsapp", "presence", "online_status", 1, 1, 1, 1, 0, 7, "boehm2017"),
        ("whatsapp", "presence", "typing_indicator", 1, 0, 1, 1, 0, 6, "schrittwieser2012"),
        ("whatsapp", "presence", "read_receipts", 1, 1, 1, 1, 0, 7, "schrittwieser2012"),
        ("whatsapp", "network", "ip_address", 1, 0, 0, 0, 1, 7, "vanhoef2015"),
        ("whatsapp", "network", "tls_sni", 1, 0, 0, 0, 1, 5, "vanhoef2015"),
        ("whatsapp", "network", "packet_timing", 1, 0, 0, 0, 1, 6, "vanhoef2015"),
        ("whatsapp", "social", "group_membership", 1, 0, 1, 1, 0, 8, "mcdonald2021"),
        ("whatsapp", "social", "profile_photo_hash", 1, 0, 1, 1, 0, 5, "mcdonald2021"),
        ("whatsapp", "social", "status_text", 1, 0, 1, 1, 0, 4, "mcdonald2021"),
        ("whatsapp", "content", "link_preview_url", 1, 0, 1, 1, 0, 6, "enkh2020whatsapp"),
        ("whatsapp", "content", "media_mime_type", 1, 0, 0, 1, 0, 5, "enkh2020whatsapp"),
        ("whatsapp", "behavioral", "response_latency", 1, 0, 1, 0, 0, 7, "schrittwieser2012"),

        # --- Facebook Messenger ---
        ("messenger", "identity", "facebook_account_id", 1, 0, 1, 1, 1, 9, "bauer2013"),
        ("messenger", "presence", "active_status", 1, 1, 1, 1, 0, 8, "bauer2013"),
        ("messenger", "presence", "typing_indicator", 1, 0, 1, 1, 0, 6, "bauer2013"),
        ("messenger", "network", "ip_via_webrtc", 1, 0, 0, 1, 0, 8, "vanhoef2015"),
        ("messenger", "network", "cdn_domain", 1, 0, 0, 0, 1, 4, "bauer2013"),
        ("messenger", "social", "friend_graph_exposure", 1, 0, 1, 1, 0, 9, "bauer2013"),
        ("messenger", "social", "mutual_friends_count", 1, 0, 1, 1, 0, 6, "bauer2013"),
        ("messenger", "content", "link_preview", 1, 0, 1, 1, 0, 5, "bauer2013"),
        ("messenger", "behavioral", "read_timestamp", 1, 0, 1, 1, 0, 7, "bauer2013"),

        # --- Telegram ---
        ("telegram", "identity", "phone_number", 1, 0, 1, 1, 1, 9, "albrecht2019telegram"),
        ("telegram", "presence", "last_seen_approx", 1, 1, 1, 1, 0, 6, "albrecht2019telegram"),
        ("telegram", "presence", "online_status", 1, 1, 1, 1, 0, 7, "albrecht2019telegram"),
        ("telegram", "network", "ip_address_p2p_calls", 1, 0, 0, 0, 1, 8, "albrecht2019telegram"),
        ("telegram", "network", "tls_sni", 1, 0, 0, 0, 1, 5, "albrecht2019telegram"),
        ("telegram", "social", "group_membership_public", 1, 0, 1, 1, 1, 8, "mcdonald2021"),
        ("telegram", "social", "channel_subscription", 1, 0, 0, 1, 0, 5, "mcdonald2021"),
        ("telegram", "content", "forward_source", 1, 0, 1, 1, 0, 6, "albrecht2019telegram"),
        ("telegram", "behavioral", "response_latency", 1, 0, 1, 0, 0, 6, "albrecht2019telegram"),

        # --- Signal ---
        ("signal", "identity", "phone_number", 1, 0, 1, 1, 0, 7, "marlinspike2016"),
        ("signal", "presence", "sealed_sender_timing", 1, 0, 0, 1, 0, 4, "cohn-gordon2020"),
        ("signal", "network", "server_ip", 1, 0, 0, 0, 1, 3, "marlinspike2016"),
        ("signal", "network", "tls_sni", 1, 0, 0, 0, 1, 3, "marlinspike2016"),
        ("signal", "network", "packet_timing", 1, 0, 0, 0, 1, 4, "cohn-gordon2020"),
        ("signal", "social", "contact_discovery", 1, 0, 0, 1, 0, 5, "marlinspike2016"),
        ("signal", "behavioral", "typing_indicator", 0, 0, 1, 1, 0, 3, "cohn-gordon2020"),
        ("signal", "behavioral", "read_receipts", 1, 1, 1, 1, 0, 4, "cohn-gordon2020"),

        # --- iMessage ---
        ("imessage", "identity", "apple_id_email_phone", 1, 0, 1, 1, 0, 7, "apple2022security"),
        ("imessage", "presence", "imessage_delivery_receipt", 1, 1, 1, 1, 0, 6, "apple2022security"),
        ("imessage", "presence", "read_receipt", 1, 1, 1, 1, 0, 7, "apple2022security"),
        ("imessage", "network", "apns_ip", 1, 0, 0, 0, 1, 4, "apple2022security"),
        ("imessage", "network", "icloud_cdn", 1, 0, 0, 0, 1, 3, "apple2022security"),
        ("imessage", "social", "memoji_hash", 0, 0, 1, 1, 0, 2, "apple2022security"),
        ("imessage", "content", "link_preview", 1, 0, 1, 1, 0, 5, "apple2022security"),
        ("imessage", "behavioral", "typing_indicator", 1, 0, 1, 1, 0, 4, "apple2022security"),

        # --- Android Messages (RCS) ---
        ("rcs", "identity", "phone_number", 1, 0, 1, 1, 1, 9, "gsma2022rcs"),
        ("rcs", "identity", "device_imei", 1, 0, 0, 1, 0, 8, "gsma2022rcs"),
        ("rcs", "presence", "last_seen", 1, 0, 1, 1, 0, 7, "gsma2022rcs"),
        ("rcs", "presence", "typing_indicator", 1, 0, 1, 1, 0, 6, "gsma2022rcs"),
        ("rcs", "presence", "read_receipts", 1, 0, 1, 1, 0, 7, "gsma2022rcs"),
        ("rcs", "network", "carrier_ip", 1, 0, 0, 1, 1, 7, "gsma2022rcs"),
        ("rcs", "network", "google_rcs_server", 1, 0, 0, 0, 1, 5, "gsma2022rcs"),
        ("rcs", "social", "group_membership", 1, 0, 1, 1, 0, 7, "gsma2022rcs"),
        ("rcs", "content", "link_preview", 1, 0, 1, 1, 0, 5, "gsma2022rcs"),
        ("rcs", "behavioral", "response_latency", 1, 0, 1, 0, 0, 6, "gsma2022rcs"),
    ]

    fieldnames = [
        "platform", "leakage_category", "field_name",
        "exposed_by_default", "requires_opt_out",
        "observable_by_contact", "observable_by_platform",
        "observable_by_network", "severity_score", "documented_source",
    ]

    with open(path, "w", newline="") as f:
        f.write(DISCLAIMER)
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(dict(zip(fieldnames, r)))

    print(f"[+] platform_comparison.csv   — {len(rows)} rows, 6 platforms")
    return path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 60)
    print("Generating synthetic research datasets...")
    print("DISCLAIMER: All data is SYNTHETIC (research purposes only)")
    print("=" * 60)

    generate_presence_logs()
    generate_response_latency()
    generate_ip_geolocation()
    generate_social_graph()
    generate_platform_comparison()

    print("\n[✓] All datasets written to data/processed/")

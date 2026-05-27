from __future__ import annotations

import math
import random
from datetime import datetime, timedelta

from .analytics import DEFAULT_LIMITS, compute_features, health_score, safety_decision
from .auth import hash_password
from .db import get_db
from .demo_profiles import HISTORY_PROFILES


DEMO_SYSTEMS = [
    ("SYS-HW-001", "Physical Prototype Gateway"),
    ("SYS-MOCK-102", "Factory Feeder A"),
    ("SYS-MOCK-203", "Cold Storage Microgrid"),
    ("SYS-MOCK-304", "Water Pump Station"),
    ("SYS-MOCK-405", "Textile Line Transformer"),
]


def init_db() -> None:
    with get_db() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS companies (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              name TEXT NOT NULL,
              contact_name TEXT NOT NULL,
              email TEXT NOT NULL UNIQUE,
              phone TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS users (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              company_id INTEGER,
              email TEXT NOT NULL UNIQUE,
              password_hash TEXT NOT NULL,
              role TEXT NOT NULL CHECK(role IN ('admin','company')),
              name TEXT NOT NULL,
              reset_token TEXT,
              FOREIGN KEY(company_id) REFERENCES companies(id)
            );
            CREATE TABLE IF NOT EXISTS areas (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              name TEXT NOT NULL,
              center_lat REAL NOT NULL,
              center_lng REAL NOT NULL,
              radius_km REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS systems (
              id TEXT PRIMARY KEY,
              company_id INTEGER NOT NULL,
              area_id INTEGER NOT NULL,
              name TEXT NOT NULL,
              location_lat REAL NOT NULL,
              location_lng REAL NOT NULL,
              status TEXT NOT NULL DEFAULT 'NORMAL',
              health_score INTEGER NOT NULL DEFAULT 100,
              installed_at TEXT NOT NULL,
              FOREIGN KEY(company_id) REFERENCES companies(id),
              FOREIGN KEY(area_id) REFERENCES areas(id)
            );
            CREATE TABLE IF NOT EXISTS load_components (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              system_id TEXT NOT NULL,
              name TEXT NOT NULL,
              priority INTEGER NOT NULL,
              critical INTEGER NOT NULL DEFAULT 0,
              rated_kw REAL NOT NULL,
              current_kw REAL NOT NULL,
              state TEXT NOT NULL DEFAULT 'ON',
              FOREIGN KEY(system_id) REFERENCES systems(id)
            );
            CREATE TABLE IF NOT EXISTS safety_limits (
              system_id TEXT PRIMARY KEY,
              voltage_min REAL NOT NULL DEFAULT 180,
              voltage_max REAL NOT NULL DEFAULT 260,
              current_max REAL NOT NULL DEFAULT 4.5,
              temperature_max REAL NOT NULL DEFAULT 40,
              updated_at TEXT NOT NULL,
              FOREIGN KEY(system_id) REFERENCES systems(id)
            );
            CREATE TABLE IF NOT EXISTS readings (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              system_id TEXT NOT NULL,
              timestamp TEXT NOT NULL,
              voltage REAL NOT NULL,
              current REAL NOT NULL,
              temperature REAL NOT NULL,
              humidity REAL NOT NULL,
              action TEXT NOT NULL DEFAULT 'NONE',
              anomaly INTEGER NOT NULL DEFAULT 0,
              reason TEXT NOT NULL DEFAULT '',
              health_score INTEGER NOT NULL DEFAULT 100,
              source TEXT NOT NULL DEFAULT 'seed',
              FOREIGN KEY(system_id) REFERENCES systems(id)
            );
            CREATE INDEX IF NOT EXISTS idx_readings_system_time ON readings(system_id, timestamp);
            CREATE TABLE IF NOT EXISTS external_signals (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              area_id INTEGER NOT NULL,
              timestamp TEXT NOT NULL,
              weather_temp REAL NOT NULL,
              demand_index REAL NOT NULL,
              tariff_level TEXT NOT NULL,
              outage_risk REAL NOT NULL,
              summary TEXT NOT NULL,
              FOREIGN KEY(area_id) REFERENCES areas(id)
            );
            CREATE TABLE IF NOT EXISTS ai_insights (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              system_id TEXT NOT NULL,
              timestamp TEXT NOT NULL,
              event_type TEXT NOT NULL,
              risk_score REAL NOT NULL,
              summary TEXT NOT NULL,
              recommendation TEXT NOT NULL,
              source TEXT NOT NULL,
              action TEXT NOT NULL,
              FOREIGN KEY(system_id) REFERENCES systems(id)
            );
            CREATE TABLE IF NOT EXISTS incidents (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              system_id TEXT NOT NULL,
              started_at TEXT NOT NULL,
              resolved_at TEXT,
              severity TEXT NOT NULL,
              title TEXT NOT NULL,
              description TEXT NOT NULL,
              action TEXT NOT NULL,
              FOREIGN KEY(system_id) REFERENCES systems(id)
            );
            CREATE TABLE IF NOT EXISTS notifications (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              system_id TEXT NOT NULL,
              timestamp TEXT NOT NULL,
              channel TEXT NOT NULL,
              recipient TEXT NOT NULL,
              message TEXT NOT NULL,
              status TEXT NOT NULL,
              FOREIGN KEY(system_id) REFERENCES systems(id)
            );
            """
        )


def demo_profile_values(system_id: str, ts: datetime, rng: random.Random) -> dict:
    hour = ts.hour + ts.minute / 60
    day_wave = max(0, math.sin((hour / 24) * math.pi))
    evening_peak = 1 if 17 <= hour <= 21 else 0
    midday_heat = 1 if 11 <= hour <= 16 else 0

    if system_id == "SYS-MOCK-102":
        voltage = 214 + rng.uniform(-18, 12) - (26 * evening_peak) + (20 if hour < 5 else 0)
        current = 2.6 + day_wave * 2.4 + evening_peak * 1.35 + rng.uniform(-0.25, 0.75)
        temp = 29 + day_wave * 8 + evening_peak * 5 + rng.uniform(-1.0, 3.0)
        humidity = 58 + rng.uniform(-5, 10)
    elif system_id == "SYS-MOCK-203":
        voltage = 226 + rng.uniform(-5, 5) - evening_peak * rng.uniform(2, 9)
        current = 1.6 + day_wave * 1.8 + evening_peak * 1.25 + rng.uniform(-0.2, 0.45)
        temp = 24 + day_wave * 7 + evening_peak * 3 + rng.uniform(-0.8, 2.2)
        humidity = 54 + rng.uniform(-4, 8)
    elif system_id == "SYS-MOCK-304":
        voltage = 229 + rng.uniform(-2.2, 2.4)
        current = 1.1 + day_wave * 0.9 + rng.uniform(-0.1, 0.22)
        temp = 23 + day_wave * 4 + rng.uniform(-0.7, 1.2)
        humidity = 50 + rng.uniform(-4, 5)
    elif system_id == "SYS-MOCK-405":
        voltage = 224 + rng.uniform(-4, 6)
        current = 2.2 + day_wave * 1.9 + midday_heat * 0.9 + rng.uniform(-0.2, 0.55)
        temp = 27 + day_wave * 10 + midday_heat * 5 + rng.uniform(-0.6, 2.8)
        humidity = 61 + rng.uniform(-6, 8)
    else:
        voltage = 228 + rng.uniform(-4, 4)
        current = 1.2 + day_wave * 2.0 + rng.uniform(-0.2, 0.45)
        temp = 24 + day_wave * 6 + rng.uniform(-0.8, 2.0)
        humidity = 55 + rng.uniform(-5, 7)

    return {
        "timestamp": ts.isoformat(timespec="seconds"),
        "voltage": round(voltage, 2),
        "current": round(max(0.2, current), 2),
        "temperature": round(temp, 2),
        "humidity": round(humidity, 2),
    }


def ensure_demo_history_profiles(db, now: datetime | None = None) -> None:
    now = now or datetime.utcnow()
    for system_id in HISTORY_PROFILES:
        exists = db.execute("SELECT id FROM systems WHERE id=?", (system_id,)).fetchone()
        if not exists:
            continue
        latest_scenario = db.execute("SELECT timestamp FROM readings WHERE system_id=? AND source='scenario' ORDER BY timestamp DESC LIMIT 1", (system_id,)).fetchone()
        if latest_scenario:
            try:
                latest_ts = datetime.fromisoformat(latest_scenario["timestamp"])
            except ValueError:
                latest_ts = now - timedelta(days=1)
            if latest_ts >= now - timedelta(hours=2):
                continue
        else:
            scenario_count = db.execute("SELECT COUNT(*) FROM readings WHERE system_id=? AND source='scenario'", (system_id,)).fetchone()[0]
            if scenario_count:
                continue
        db.execute("DELETE FROM readings WHERE system_id=? AND source IN ('seed','scenario')", (system_id,))
        rng = random.Random(f"{system_id}-presentation-profile")
        history: list[dict] = []
        for minutes in range(30 * 24 * 60, -1, -30):
            reading = demo_profile_values(system_id, now - timedelta(minutes=minutes), rng)
            features = compute_features([*history[-20:], reading])
            safety = safety_decision(reading, DEFAULT_LIMITS)
            score = health_score(reading, features, DEFAULT_LIMITS)
            history.append({**reading, "action": safety["action"], "anomaly": int(safety["anomaly"]), "reason": safety["reason"], "health_score": score})
            db.execute(
                "INSERT INTO readings(system_id,timestamp,voltage,current,temperature,humidity,action,anomaly,reason,health_score,source) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    system_id,
                    reading["timestamp"],
                    reading["voltage"],
                    reading["current"],
                    reading["temperature"],
                    reading["humidity"],
                    safety["action"],
                    int(safety["anomaly"]),
                    safety["reason"],
                    score,
                    "scenario",
                ),
            )
        latest = history[-1]
        db.execute(
            "UPDATE systems SET status=?, health_score=? WHERE id=?",
            ("CRITICAL" if latest["action"] == "SHED_ALL" else "WARNING" if latest["action"] == "SHED_P3" else "NORMAL", latest["health_score"], system_id),
        )


def seed_demo(force: bool = False) -> None:
    init_db()
    with get_db() as db:
        existing = db.execute("SELECT COUNT(*) FROM systems").fetchone()[0]
        if force:
            for table in ["notifications", "incidents", "ai_insights", "external_signals", "readings", "safety_limits", "load_components", "systems", "users", "companies", "areas"]:
                db.execute(f"DELETE FROM {table}")
            existing = 0

        try:
            db.execute("ALTER TABLE companies ADD COLUMN phone TEXT NOT NULL DEFAULT ''")
        except Exception:
            pass

        if existing and not force:
            ensure_demo_history_profiles(db)
            return

        db.execute("INSERT INTO companies(name,contact_name,email,phone) VALUES (?,?,?,?)", ("ELPA Demo Industries", "Mekdes Alemu", "ops@demo-client.local", "+251911000111"))
        company_id = db.execute("SELECT id FROM companies WHERE email=?", ("ops@demo-client.local",)).fetchone()[0]
        db.execute("INSERT INTO users(company_id,email,password_hash,role,name) VALUES (?,?,?,?,?)", (None, "admin@elpa.local", hash_password("admin123"), "admin", "ELPA System Admin"))
        db.execute("INSERT INTO users(company_id,email,password_hash,role,name) VALUES (?,?,?,?,?)", (company_id, "client@client.local", hash_password("client123"), "company", "Client Operator"))

        areas = [
            ("Addis Central", 9.0301, 38.7612, 8.5),
            ("Bole Industrial", 8.9956, 38.7890, 6.0),
            ("Akaki-Kality", 8.8785, 38.7891, 10.0),
        ]
        for area in areas:
            db.execute("INSERT INTO areas(name,center_lat,center_lng,radius_km) VALUES (?,?,?,?)", area)

        area_rows = db.execute("SELECT id,name,center_lat,center_lng FROM areas").fetchall()
        systems = [
            (DEMO_SYSTEMS[0][0], DEMO_SYSTEMS[0][1], area_rows[0]),
            (DEMO_SYSTEMS[1][0], DEMO_SYSTEMS[1][1], area_rows[1]),
            (DEMO_SYSTEMS[2][0], DEMO_SYSTEMS[2][1], area_rows[1]),
            (DEMO_SYSTEMS[3][0], DEMO_SYSTEMS[3][1], area_rows[2]),
            (DEMO_SYSTEMS[4][0], DEMO_SYSTEMS[4][1], area_rows[2]),
        ]
        now = datetime.utcnow()
        for idx, (system_id, name, area) in enumerate(systems):
            lat = area["center_lat"] + (idx - 2) * 0.012
            lng = area["center_lng"] + (idx % 3 - 1) * 0.014
            db.execute(
                "INSERT INTO systems(id,company_id,area_id,name,location_lat,location_lng,status,health_score,installed_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (system_id, company_id, area["id"], name, lat, lng, "NORMAL", 92 - idx * 3, (now - timedelta(days=120 + idx * 18)).isoformat(timespec="seconds")),
            )
            components = [
                ("Priority 3 Water Heater", 3, 0, 2.2, 1.4),
                ("Priority 2 Cooling Unit", 2, 1 if idx == 2 else 0, 3.0, 1.8),
            ]
            for component in components:
                db.execute(
                    "INSERT INTO load_components(system_id,name,priority,critical,rated_kw,current_kw,state) VALUES (?,?,?,?,?,?,?)",
                    (system_id, *component, "ON"),
                )
            db.execute(
                "INSERT INTO safety_limits(system_id,voltage_min,voltage_max,current_max,temperature_max,updated_at) VALUES (?,?,?,?,?,?)",
                (system_id, 180.0, 260.0, 4.5, 40.0, now.isoformat(timespec="seconds")),
            )

        random.seed(42)
        for area in area_rows:
            for hours in range(0, 24 * 30, 6):
                ts = now - timedelta(hours=hours)
                demand = 0.42 + 0.24 * math.sin(hours / 13) + random.random() * 0.18
                temp = 22 + 8 * math.sin(hours / 31) + random.random() * 4
                tariff = "peak" if demand > 0.62 else "standard"
                summary = f"{area['name']} demand {demand:.2f}, {tariff} tariff, weather {temp:.1f}C"
                db.execute(
                    "INSERT INTO external_signals(area_id,timestamp,weather_temp,demand_index,tariff_level,outage_risk,summary) VALUES (?,?,?,?,?,?,?)",
                    (area["id"], ts.isoformat(timespec="seconds"), temp, demand, tariff, min(0.95, demand + max(0, temp - 30) / 50), summary),
                )

        ensure_demo_history_profiles(db, now)

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta

from .auth import hash_password
from .db import get_db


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


def seed_demo(force: bool = False) -> None:
    init_db()
    with get_db() as db:
        existing = db.execute("SELECT COUNT(*) FROM systems").fetchone()[0]
        if existing and not force:
            return
        if force:
            for table in ["notifications", "incidents", "ai_insights", "external_signals", "readings", "safety_limits", "load_components", "systems", "users", "companies", "areas"]:
                db.execute(f"DELETE FROM {table}")

        try:
            db.execute("ALTER TABLE companies ADD COLUMN phone TEXT NOT NULL DEFAULT ''")
        except Exception:
            pass

        db.execute("INSERT INTO companies(name,contact_name,email,phone) VALUES (?,?,?,?)", ("ELPA Demo Industries", "Mekdes Alemu", "ops@demo-client.local", "+251911000111"))
        company_id = db.execute("SELECT id FROM companies WHERE email=?", ("ops@demo-client.local",)).fetchone()[0]
        db.execute("INSERT INTO users(company_id,email,password_hash,role,name) VALUES (?,?,?,?,?)", (None, "admin@elpa.local", hash_password("admin123"), "admin", "ELPA System Admin"))
        db.execute("INSERT INTO users(company_id,email,password_hash,role,name) VALUES (?,?,?,?,?)", (company_id, "client@company.local", hash_password("client123"), "company", "Company Operator"))

        areas = [
            ("Addis Central", 9.0301, 38.7612, 8.5),
            ("Bole Industrial", 8.9956, 38.7890, 6.0),
            ("Akaki-Kality", 8.8785, 38.7891, 10.0),
        ]
        for area in areas:
            db.execute("INSERT INTO areas(name,center_lat,center_lng,radius_km) VALUES (?,?,?,?)", area)

        area_rows = db.execute("SELECT id,name,center_lat,center_lng FROM areas").fetchall()
        systems = [
            ("SYS-HW-001", "Physical Prototype Gateway", area_rows[0]),
            ("SYS-MOCK-102", "Factory Feeder A", area_rows[1]),
            ("SYS-MOCK-203", "Cold Storage Microgrid", area_rows[1]),
            ("SYS-MOCK-304", "Water Pump Station", area_rows[2]),
            ("SYS-MOCK-405", "Textile Line Transformer", area_rows[2]),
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

        system_rows = db.execute("SELECT id,area_id FROM systems").fetchall()
        for sys_idx, system in enumerate(system_rows):
            for minutes in range(30 * 24 * 60, -1, -30):
                ts = now - timedelta(minutes=minutes)
                day_wave = math.sin((ts.hour / 24) * math.pi)
                current = 1.1 + day_wave * 2.6 + random.random() * 0.8 + sys_idx * 0.12
                temp = 24 + day_wave * 9 + random.random() * 3
                voltage = 228 + random.uniform(-5, 5)
                if system["id"] == "SYS-MOCK-203" and ts.hour in (18, 19):
                    current += 2.0
                    temp += 6
                action = "NONE"
                anomaly = 0
                reason = ""
                health = 96
                if current > 4.5 and temp > 40:
                    action, anomaly, reason, health = "SHED_ALL", 1, "Seeded transformer stress pattern", 52
                elif current > 4.5 or temp > 40:
                    action, anomaly, reason, health = "SHED_P3", 1, "Seeded warning pattern", 70
                db.execute(
                    "INSERT INTO readings(system_id,timestamp,voltage,current,temperature,humidity,action,anomaly,reason,health_score,source) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (system["id"], ts.isoformat(timespec="seconds"), voltage, current, temp, 56 + random.random() * 12, action, anomaly, reason, health, "seed"),
                )

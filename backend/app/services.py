from __future__ import annotations

import csv
import io
import os
import secrets
from datetime import datetime, timedelta, timezone
from statistics import pstdev

from fastapi import HTTPException

from .agent import grid_chat_response, local_agent_insight, openrouter_summary
from .analytics import DEFAULT_LIMITS, compute_features, health_score, normalized_limits, safety_decision
from .auth import create_token, hash_password, verify_password
from .config import DEFAULT_SYSTEM_ID
from .db import get_db, row_to_dict, rows_to_dicts
from .demo_profiles import history_profile_for_system


RANGE_DAYS = {"daily": 1, "weekly": 7, "monthly": 30}
RANGE_ALIASES = {"last_ten_minutes": "last_10_minutes", "ten_minutes": "last_10_minutes", "ytd": "year_to_date"}


def range_start(range_name: str = "daily") -> str:
    selected = RANGE_ALIASES.get(range_name, range_name)
    now = datetime.utcnow()
    if selected == "last_10_minutes":
        return (now - timedelta(minutes=10)).isoformat(timespec="seconds")
    if selected == "year_to_date":
        return datetime(now.year, 1, 1).isoformat(timespec="seconds")
    days = RANGE_DAYS.get(selected, 1)
    return (now - timedelta(days=days)).isoformat(timespec="seconds")


def authenticate(email: str, password: str) -> dict:
    with get_db() as db:
        user = row_to_dict(db.execute("SELECT id,email,password_hash,role,company_id,name FROM users WHERE email=?", (email,)).fetchone())
    if not user or not verify_password(password, user["password_hash"]):
        raise HTTPException(401, "Invalid email or password")
    token = create_token(user)
    user.pop("password_hash", None)
    return {"access_token": token, "token_type": "bearer", "user": user}


def create_customer(account_name: str, contact_name: str, phone: str, email: str, password: str, systems: list[dict]) -> dict:
    with get_db() as db:
        db.execute("INSERT INTO companies(name,contact_name,email,phone) VALUES (?,?,?,?)", (account_name, contact_name, email, phone))
        company_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        db.execute(
            "INSERT INTO users(company_id,email,password_hash,role,name) VALUES (?,?,?,?,?)",
            (company_id, email, hash_password(password), "company", contact_name),
        )
        created_systems = []
        default_area = db.execute("SELECT id FROM areas ORDER BY id LIMIT 1").fetchone()["id"]
        for item in systems:
            system_id = item["system_id"].strip()
            db.execute(
                "INSERT INTO systems(id,company_id,area_id,name,location_lat,location_lng,status,health_score,installed_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    system_id,
                    company_id,
                    item.get("area_id") or default_area,
                    item["name"],
                    float(item["latitude"]),
                    float(item["longitude"]),
                    "NORMAL",
                    100,
                    datetime.utcnow().isoformat(timespec="seconds"),
                ),
            )
            for component in [("Priority 3 Water Heater", 3, 0, 2.2, 1.43), ("Priority 2 Cooling Unit", 2, 0, 3.0, 1.95)]:
                db.execute(
                    "INSERT INTO load_components(system_id,name,priority,critical,rated_kw,current_kw,state) VALUES (?,?,?,?,?,?,?)",
                    (system_id, *component, "ON"),
                )
            db.execute(
                "INSERT INTO safety_limits(system_id,voltage_min,voltage_max,current_max,temperature_max,updated_at) VALUES (?,?,?,?,?,?)",
                (
                    system_id,
                    DEFAULT_LIMITS["voltage_min"],
                    DEFAULT_LIMITS["voltage_max"],
                    DEFAULT_LIMITS["current_max"],
                    DEFAULT_LIMITS["temperature_max"],
                    datetime.utcnow().isoformat(timespec="seconds"),
                ),
            )
            created_systems.append(system_id)
        return {"id": company_id, "name": account_name, "contact_name": contact_name, "phone": phone, "email": email, "systems": created_systems}


def request_reset(email: str) -> dict:
    token = secrets.token_urlsafe(18)
    with get_db() as db:
        db.execute("UPDATE users SET reset_token=? WHERE email=?", (token, email))
    if os.getenv("GRID_DEMO_MODE") == "1":
        return {"status": "mock_sent", "reset_token": token}
    return {"status": "sent_if_account_exists"}


def confirm_reset(token: str, password: str) -> dict:
    with get_db() as db:
        row = db.execute("SELECT id FROM users WHERE reset_token=?", (token,)).fetchone()
        if not row:
            raise HTTPException(400, "Invalid reset token")
        db.execute("UPDATE users SET password_hash=?, reset_token=NULL WHERE id=?", (hash_password(password), row["id"]))
    return {"status": "password_updated"}


def get_latest_external(area_id: int) -> dict | None:
    with get_db() as db:
        return row_to_dict(db.execute("SELECT * FROM external_signals WHERE area_id=? ORDER BY timestamp DESC LIMIT 1", (area_id,)).fetchone())


def safety_limits_for_system(db, system_id: str) -> dict:
    row = row_to_dict(db.execute(
        "SELECT voltage_min, voltage_max, current_max, temperature_max FROM safety_limits WHERE system_id=?",
        (system_id,),
    ).fetchone())
    return normalized_limits(row)


def status_for_action(action: str) -> str:
    if action == "SHED_ALL":
        return "CRITICAL"
    if action == "SHED_P3":
        return "WARNING"
    return "NORMAL"


def latest_physical_reading(db) -> dict | None:
    live = row_to_dict(db.execute(
        "SELECT * FROM readings WHERE system_id=? AND source='live' ORDER BY timestamp DESC LIMIT 1",
        (DEFAULT_SYSTEM_ID,),
    ).fetchone())
    if live:
        return live
    return row_to_dict(db.execute(
        "SELECT * FROM readings WHERE system_id=? ORDER BY timestamp DESC LIMIT 1",
        (DEFAULT_SYSTEM_ID,),
    ).fetchone())


def project_physical_reading(db, source_reading: dict | None, system: dict) -> dict | None:
    if not source_reading:
        return None
    reading = dict(source_reading)
    reading["system_id"] = system["id"]
    reading["source_system_id"] = source_reading["system_id"]
    is_live = source_reading.get("source") == "live"
    if system["id"] == source_reading["system_id"]:
        reading["source"] = "live" if is_live else "prototype_snapshot"
    else:
        reading["source"] = "live_mirror" if is_live else "prototype_mirror"
    limits = safety_limits_for_system(db, system["id"])
    safety = safety_decision(reading, limits)
    features = compute_features([reading])
    score = health_score(reading, features, limits)
    reading["action"] = safety["action"]
    reading["anomaly"] = int(safety["anomaly"])
    reading["reason"] = safety["reason"]
    reading["health_score"] = score
    return reading


def assert_system_access(db, system_id: str, user: dict) -> dict:
    system = row_to_dict(db.execute(
        "SELECT systems.*, companies.name AS company_name, areas.name AS area_name FROM systems JOIN companies ON companies.id=systems.company_id JOIN areas ON areas.id=systems.area_id WHERE systems.id=?",
        (system_id,),
    ).fetchone())
    if not system:
        raise HTTPException(404, "System not found")
    if user["role"] != "admin" and system["company_id"] != user["company_id"]:
        raise HTTPException(403, "Not allowed")
    return system


def ensure_system_access(system_id: str, user: dict) -> dict:
    with get_db() as db:
        return assert_system_access(db, system_id, user)


def update_safety_limits(system_id: str, user: dict, limits: dict) -> dict:
    next_limits = normalized_limits(limits)
    if next_limits["voltage_min"] >= next_limits["voltage_max"]:
        raise HTTPException(400, "Voltage minimum must be lower than voltage maximum")
    if next_limits["current_max"] <= 0 or next_limits["temperature_max"] <= 0:
        raise HTTPException(400, "Current and temperature limits must be positive")
    with get_db() as db:
        assert_system_access(db, system_id, user)
        db.execute(
            """
            INSERT INTO safety_limits(system_id,voltage_min,voltage_max,current_max,temperature_max,updated_at)
            VALUES (?,?,?,?,?,?)
            ON CONFLICT(system_id) DO UPDATE SET
              voltage_min=excluded.voltage_min,
              voltage_max=excluded.voltage_max,
              current_max=excluded.current_max,
              temperature_max=excluded.temperature_max,
              updated_at=excluded.updated_at
            """,
            (
                system_id,
                next_limits["voltage_min"],
                next_limits["voltage_max"],
                next_limits["current_max"],
                next_limits["temperature_max"],
                datetime.utcnow().isoformat(timespec="seconds"),
            ),
        )
    return next_limits


def parse_chat_window(range_name: str, start_date: str | None = None, end_date: str | None = None) -> tuple[str, str, str]:
    def parse_bound(value: str, is_end: bool = False) -> datetime:
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            raise HTTPException(400, "Date range values must be ISO dates or datetimes")
        if parsed.tzinfo:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        if len(value.strip()) == 10 and is_end:
            parsed = parsed.replace(hour=23, minute=59, second=59, microsecond=0)
        return parsed.replace(microsecond=0)

    end_dt = parse_bound(end_date, True) if end_date else datetime.utcnow().replace(microsecond=0)
    start_dt = parse_bound(start_date) if start_date else datetime.fromisoformat(range_start(range_name))
    if start_dt > end_dt:
        raise HTTPException(400, "Start date must be before end date")
    label = f"{start_dt.isoformat(timespec='seconds')} to {end_dt.isoformat(timespec='seconds')}"
    return start_dt.isoformat(timespec="seconds"), end_dt.isoformat(timespec="seconds"), label


def number_or_zero(value, digits: int = 2) -> float:
    if value is None:
        return 0
    return round(float(value), digits)


def weighted_average(systems: list[dict], metric: str, digits: int = 2) -> float:
    total = sum(system["readings_count"] for system in systems)
    if not total:
        return 0
    value = sum(system["averages"][metric] * system["readings_count"] for system in systems)
    return round(value / total, digits)


def minmax_for_systems(systems: list[dict], metric: str) -> list[float]:
    systems_with_data = [system for system in systems if system["readings_count"]]
    if not systems_with_data:
        return [0, 0]
    return [
        min(system["ranges"][metric][0] for system in systems_with_data),
        max(system["ranges"][metric][1] for system in systems_with_data),
    ]


def build_chat_briefing(context: dict) -> dict:
    systems = context["systems"]
    total_readings = sum(system["readings_count"] for system in systems)
    state_counts = {
        "normal": sum(system["state_counts"]["normal"] for system in systems),
        "warning": sum(system["state_counts"]["warning"] for system in systems),
        "critical": sum(system["state_counts"]["critical"] for system in systems),
        "anomaly": sum(system["state_counts"]["anomaly"] for system in systems),
    }
    ranked = sorted(
        systems,
        key=lambda system: (
            system["state_counts"]["critical"],
            system["state_counts"]["warning"],
            system["state_counts"]["anomaly"],
            -system["averages"]["health_score"],
        ),
        reverse=True,
    )
    worst_systems = [
        {
            "system_id": system["system_id"],
            "name": system["system_name"],
            "readings": system["readings_count"],
            "health": system["averages"]["health_score"],
            "warning": system["state_counts"]["warning"],
            "critical": system["state_counts"]["critical"],
            "anomaly": system["state_counts"]["anomaly"],
            "voltage_range": system["ranges"]["voltage"],
            "current_range": system["ranges"]["current"],
            "temperature_range": system["ranges"]["temperature"],
        }
        for system in ranked[:3]
        if system["readings_count"]
    ]
    latest_live = context["latest_physical_prototype_snapshot"] or {}
    return {
        "window": context["date_window"]["label"],
        "scope": context["scope"],
        "systems_count": context["systems_count"],
        "readings_count": total_readings,
        "state_counts": state_counts,
        "fleet_averages": {
            "voltage": weighted_average(systems, "voltage"),
            "current": weighted_average(systems, "current"),
            "temperature": weighted_average(systems, "temperature"),
            "health_score": weighted_average(systems, "health_score", 0),
        },
        "fleet_ranges": {
            "voltage": minmax_for_systems(systems, "voltage"),
            "current": minmax_for_systems(systems, "current"),
            "temperature": minmax_for_systems(systems, "temperature"),
        },
        "worst_systems": worst_systems,
        "latest_live_reading": {
            "system_id": latest_live.get("system_id"),
            "timestamp": latest_live.get("timestamp"),
            "voltage": latest_live.get("voltage"),
            "current": latest_live.get("current"),
            "temperature": latest_live.get("temperature"),
            "action": latest_live.get("action"),
            "reason": latest_live.get("reason"),
        } if latest_live else None,
    }


def chat_data_summary_text(context: dict) -> str:
    brief = context["computed_briefing"]
    states = brief["state_counts"]
    if not brief["readings_count"]:
        return f"No readings were found for {brief['window']} in the selected scope."
    averages = brief["fleet_averages"]
    ranges = brief["fleet_ranges"]
    worst = brief["worst_systems"][0] if brief["worst_systems"] else None
    worst_text = ""
    if worst:
        worst_text = (
            f" The most stressed system is {worst['system_id']} ({worst['name']}): "
            f"{worst['warning']} warning readings, {worst['critical']} critical readings, "
            f"{worst['anomaly']} anomalous readings, and average health {worst['health']}."
        )
    return (
        f"Actual data summary for {brief['window']}: {brief['readings_count']} readings across {brief['systems_count']} system(s). "
        f"Reading states were {states['normal']} normal, {states['warning']} warning, {states['critical']} critical, with {states['anomaly']} anomalous readings. "
        f"Fleet averages were {averages['voltage']} V, {averages['current']} A, {averages['temperature']} C, and health {averages['health_score']}. "
        f"Observed ranges were voltage {ranges['voltage'][0]}-{ranges['voltage'][1]} V, current {ranges['current'][0]}-{ranges['current'][1]} A, and temperature {ranges['temperature'][0]}-{ranges['temperature'][1]} C."
        f"{worst_text}"
    )


def chat_data_interpretation_text(context: dict) -> str:
    brief = context["computed_briefing"]
    if not brief["readings_count"]:
        return "There is not enough telemetry in that window to judge behavior. Try a wider range or wait for more live readings."
    states = brief["state_counts"]
    ranges = brief["fleet_ranges"]
    anomaly_ratio = states["anomaly"] / brief["readings_count"]
    if states["critical"]:
        condition = "critical pressure"
    elif states["warning"] or anomaly_ratio > 0.15:
        condition = "warning pressure"
    else:
        condition = "mostly stable operation"
    voltage_note = "Voltage crossed the configured safe band, so supply quality was unstable." if ranges["voltage"][0] < DEFAULT_LIMITS["voltage_min"] or ranges["voltage"][1] > DEFAULT_LIMITS["voltage_max"] else "Voltage stayed inside the configured safe band."
    current_note = "Current peaked above the default safety limit, so load stress was a real issue." if ranges["current"][1] > DEFAULT_LIMITS["current_max"] else "Current stayed below the default safety limit."
    temp_note = "Temperature also exceeded the default thermal limit, so overheating risk was present." if ranges["temperature"][1] > DEFAULT_LIMITS["temperature_max"] else "Temperature stayed below the default thermal limit."
    worst = brief["worst_systems"][0] if brief["worst_systems"] else None
    focus = f" Focus first on {worst['system_id']} because it has the heaviest warning, critical, and anomaly load in this window." if worst else ""
    return f"In plain language, this window shows {condition}, not a clean normal period. {voltage_note} {current_note} {temp_note}{focus}"


def wants_range_summary(message: str) -> bool:
    text = message.lower()
    return any(word in text for word in ["summarize", "summarise", "summary", "date range", "range", "how everything is going", "system behaving"])


def plain_chat_text(text: str) -> str:
    cleaned = text.replace("**", "").replace("__", "")
    lines = []
    for line in cleaned.splitlines():
        stripped = line.strip()
        if stripped.startswith("### "):
            stripped = stripped[4:]
        elif stripped.startswith("## "):
            stripped = stripped[3:]
        elif stripped.startswith("# "):
            stripped = stripped[2:]
        elif stripped.startswith("- "):
            stripped = stripped[2:]
        lines.append(stripped)
    return "\n".join(line for line in lines if line).strip()


def chat_systems_for_user(db, user: dict, system_id: str | None) -> list[dict]:
    if system_id:
        return [assert_system_access(db, system_id, user)]
    where, params = accessible_system_filter(user)
    return rows_to_dicts(db.execute(
        f"""
        SELECT systems.*, companies.name AS company_name, areas.name AS area_name
        FROM systems
        JOIN companies ON companies.id=systems.company_id
        JOIN areas ON areas.id=systems.area_id
        WHERE {where}
        ORDER BY systems.id
        """,
        params,
    ).fetchall())


def reading_summary_for_system(db, system: dict, start: str, end: str) -> dict:
    aggregate = row_to_dict(db.execute(
        """
        SELECT COUNT(*) AS readings_count,
               AVG(voltage) AS avg_voltage, MIN(voltage) AS min_voltage, MAX(voltage) AS max_voltage,
               AVG(current) AS avg_current, MIN(current) AS min_current, MAX(current) AS max_current,
               AVG(temperature) AS avg_temperature, MIN(temperature) AS min_temperature, MAX(temperature) AS max_temperature,
               AVG(humidity) AS avg_humidity,
               AVG(health_score) AS avg_health,
               SUM(CASE WHEN action='NONE' THEN 1 ELSE 0 END) AS normal_count,
               SUM(CASE WHEN action='SHED_P3' THEN 1 ELSE 0 END) AS warning_count,
               SUM(CASE WHEN action='SHED_ALL' THEN 1 ELSE 0 END) AS critical_count,
               SUM(CASE WHEN anomaly=1 THEN 1 ELSE 0 END) AS anomaly_count
        FROM readings
        WHERE system_id=? AND timestamp BETWEEN ? AND ?
        """,
        (system["id"], start, end),
    ).fetchone()) or {}
    latest_in_window = row_to_dict(db.execute(
        "SELECT * FROM readings WHERE system_id=? AND timestamp BETWEEN ? AND ? ORDER BY timestamp DESC LIMIT 1",
        (system["id"], start, end),
    ).fetchone())
    latest_any = row_to_dict(db.execute(
        "SELECT * FROM readings WHERE system_id=? ORDER BY timestamp DESC LIMIT 1",
        (system["id"],),
    ).fetchone())
    recent_for_features = rows_to_dicts(db.execute(
        "SELECT * FROM readings WHERE system_id=? AND timestamp BETWEEN ? AND ? ORDER BY timestamp DESC LIMIT 40",
        (system["id"], start, end),
    ).fetchall())
    source_counts = rows_to_dicts(db.execute(
        "SELECT source, COUNT(*) AS count FROM readings WHERE system_id=? AND timestamp BETWEEN ? AND ? GROUP BY source ORDER BY source",
        (system["id"], start, end),
    ).fetchall())
    external = row_to_dict(db.execute(
        "SELECT * FROM external_signals WHERE area_id=? AND timestamp<=? ORDER BY timestamp DESC LIMIT 1",
        (system["area_id"], end),
    ).fetchone())
    return {
        "system_id": system["id"],
        "system_name": system["name"],
        "company_name": system["company_name"],
        "area_name": system["area_name"],
        "status": system["status"],
        "current_health_score": system["health_score"],
        "readings_count": int(aggregate.get("readings_count") or 0),
        "averages": {
            "voltage": number_or_zero(aggregate.get("avg_voltage")),
            "current": number_or_zero(aggregate.get("avg_current")),
            "temperature": number_or_zero(aggregate.get("avg_temperature")),
            "humidity": number_or_zero(aggregate.get("avg_humidity")),
            "health_score": number_or_zero(aggregate.get("avg_health"), 0),
        },
        "ranges": {
            "voltage": [number_or_zero(aggregate.get("min_voltage")), number_or_zero(aggregate.get("max_voltage"))],
            "current": [number_or_zero(aggregate.get("min_current")), number_or_zero(aggregate.get("max_current"))],
            "temperature": [number_or_zero(aggregate.get("min_temperature")), number_or_zero(aggregate.get("max_temperature"))],
        },
        "state_counts": {
            "normal": int(aggregate.get("normal_count") or 0),
            "warning": int(aggregate.get("warning_count") or 0),
            "critical": int(aggregate.get("critical_count") or 0),
            "anomaly": int(aggregate.get("anomaly_count") or 0),
        },
        "latest_in_window": latest_in_window,
        "latest_available": latest_any,
        "features": compute_features(recent_for_features),
        "safety_limits": safety_limits_for_system(db, system["id"]),
        "source_counts": source_counts,
        "external_signal": external,
    }


def build_chat_context(user: dict, system_id: str | None, range_name: str, start_date: str | None, end_date: str | None) -> dict:
    start, end, label = parse_chat_window(range_name, start_date, end_date)
    with get_db() as db:
        systems = chat_systems_for_user(db, user, system_id)
        if not systems:
            raise HTTPException(404, "No accessible systems found for chat analysis")
        system_ids = [system["id"] for system in systems]
        placeholders = ",".join("?" for _ in system_ids)
        system_summaries = [reading_summary_for_system(db, system, start, end) for system in systems]
        reading_samples = rows_to_dicts(db.execute(
            f"""
            SELECT system_id,timestamp,voltage,current,temperature,humidity,action,anomaly,reason,health_score,source
            FROM readings
            WHERE system_id IN ({placeholders}) AND timestamp BETWEEN ? AND ?
            ORDER BY timestamp DESC
            LIMIT 40
            """,
            (*system_ids, start, end),
        ).fetchall())
        insights = rows_to_dicts(db.execute(
            f"""
            SELECT system_id,timestamp,event_type,risk_score,summary,recommendation,source,action
            FROM ai_insights
            WHERE system_id IN ({placeholders}) AND timestamp BETWEEN ? AND ?
            ORDER BY timestamp DESC
            LIMIT 20
            """,
            (*system_ids, start, end),
        ).fetchall())
        incidents = rows_to_dicts(db.execute(
            f"""
            SELECT system_id,started_at,severity,title,description,action
            FROM incidents
            WHERE system_id IN ({placeholders}) AND started_at BETWEEN ? AND ?
            ORDER BY started_at DESC
            LIMIT 20
            """,
            (*system_ids, start, end),
        ).fetchall())
        notifications = rows_to_dicts(db.execute(
            f"""
            SELECT system_id,timestamp,channel,recipient,message,status
            FROM notifications
            WHERE system_id IN ({placeholders}) AND timestamp BETWEEN ? AND ?
            ORDER BY timestamp DESC
            LIMIT 20
            """,
            (*system_ids, start, end),
        ).fetchall())
        live_readings = rows_to_dicts(db.execute(
            """
            SELECT system_id,timestamp,voltage,current,temperature,humidity,action,anomaly,reason,health_score,source
            FROM readings
            WHERE system_id=? AND source='live'
            ORDER BY timestamp DESC
            LIMIT 25
            """,
            (DEFAULT_SYSTEM_ID,),
        ).fetchall())
        live_snapshot = latest_physical_reading(db)
    context = {
        "date_window": {"start": start, "end": end, "label": label, "requested_range": range_name},
        "scope": "selected_system" if system_id else "accessible_systems",
        "systems_count": len(system_summaries),
        "systems": system_summaries,
        "latest_physical_prototype_snapshot": live_snapshot,
        "rolling_live_prototype_readings": live_readings,
        "reading_samples_newest_first": reading_samples,
        "recent_ai_insights": insights,
        "incidents": incidents,
        "notifications": notifications,
        "safety_note": "The safety governor makes relay decisions; the AI chat explains and summarizes data.",
    }
    context["computed_briefing"] = build_chat_briefing(context)
    context["required_data_summary"] = chat_data_summary_text(context)
    return context


def chat_with_grid_ai(body: dict, user: dict) -> dict:
    messages = body["messages"]
    if not messages or messages[-1].get("role") != "user":
        raise HTTPException(400, "Chat requires a latest user message")
    context = build_chat_context(
        user,
        body.get("system_id"),
        body.get("range") or "daily",
        body.get("start_date"),
        body.get("end_date"),
    )
    is_summary = wants_range_summary(messages[-1].get("content", ""))
    source = "computed_summary"
    try:
        if is_summary:
            reply = f"{context['required_data_summary']}\n\n{chat_data_interpretation_text(context)}"
        else:
            reply = plain_chat_text(grid_chat_response(context, messages))
            source = "openrouter"
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"AI provider request failed: {exc}")
    total_readings = sum(system["readings_count"] for system in context["systems"])
    return {
        "reply": reply,
        "source": source,
        "range": context["date_window"],
        "systems_count": context["systems_count"],
        "readings_count": total_readings,
    }


def process_reading(data: dict, source: str = "live") -> dict:
    system_id = data.get("system_id") or DEFAULT_SYSTEM_ID
    timestamp = data.get("timestamp") or datetime.utcnow().isoformat(timespec="seconds")
    with get_db() as db:
        system = row_to_dict(db.execute("SELECT * FROM systems WHERE id=?", (system_id,)).fetchone())
        if not system:
            system_id = DEFAULT_SYSTEM_ID
            system = row_to_dict(db.execute("SELECT * FROM systems WHERE id=?", (system_id,)).fetchone())
        reading = {
            "system_id": system_id,
            "timestamp": timestamp,
            "voltage": float(data["voltage"]),
            "current": float(data["current"]),
            "temperature": float(data["temperature"]),
            "humidity": float(data["humidity"]),
        }
        reading["power_kw"] = round((reading["voltage"] * reading["current"]) / 1000, 2)
        limits = safety_limits_for_system(db, system_id)
        recent = rows_to_dicts(db.execute("SELECT * FROM readings WHERE system_id=? ORDER BY timestamp DESC LIMIT 20", (system_id,)).fetchall())
        features = compute_features([reading, *recent])
        safety = safety_decision(reading, limits)
        score = health_score(reading, features, limits)
        db.execute(
            "INSERT INTO readings(system_id,timestamp,voltage,current,temperature,humidity,action,anomaly,reason,health_score,source) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (system_id, timestamp, reading["voltage"], reading["current"], reading["temperature"], reading["humidity"], safety["action"], int(safety["anomaly"]), safety["reason"], score, source),
        )
        status = "CRITICAL" if safety["action"] == "SHED_ALL" else "WARNING" if safety["action"] == "SHED_P3" else "NORMAL"
        db.execute("UPDATE systems SET status=?, health_score=? WHERE id=?", (status, score, system_id))
        if safety["action"] == "SHED_ALL":
            db.execute("UPDATE load_components SET state='OFF', current_kw=0 WHERE system_id=?", (system_id,))
        elif safety["action"] == "SHED_P3":
            db.execute("UPDATE load_components SET state=CASE WHEN priority=3 THEN 'OFF' ELSE 'ON' END, current_kw=CASE WHEN priority=3 THEN 0 ELSE rated_kw*0.60 END WHERE system_id=?", (system_id,))
        else:
            db.execute("UPDATE load_components SET state='ON', current_kw=rated_kw*0.65 WHERE system_id=?", (system_id,))
        external = row_to_dict(db.execute("SELECT * FROM external_signals WHERE area_id=? ORDER BY timestamp DESC LIMIT 1", (system["area_id"],)).fetchone())
        local = local_agent_insight(reading, features, safety, external, limits)
        insight = openrouter_summary(reading, features, safety, local)
        db.execute(
            "INSERT INTO ai_insights(system_id,timestamp,event_type,risk_score,summary,recommendation,source,action) VALUES (?,?,?,?,?,?,?,?)",
            (system_id, timestamp, insight["event_type"], insight["risk_score"], insight["summary"], insight["recommendation"], insight["source"], safety["action"]),
        )
        if safety["anomaly"]:
            severity = "critical" if safety["action"] == "SHED_ALL" else "warning"
            db.execute(
                "INSERT INTO incidents(system_id,started_at,severity,title,description,action) VALUES (?,?,?,?,?,?)",
                (system_id, timestamp, severity, insight["event_type"].replace("_", " ").title(), safety["reason"], safety["action"]),
            )
        for channel in insight["notification_plan"]:
            db.execute(
                "INSERT INTO notifications(system_id,timestamp,channel,recipient,message,status) VALUES (?,?,?,?,?,?)",
                (system_id, timestamp, channel, "operator-demo", insight["summary"], "mock_logged"),
            )
    return {
        "status": "ok",
        "system_id": system_id,
        "anomaly": safety["anomaly"],
        "reason": safety["reason"],
        "action": safety["action"],
        "relay1": safety["relay1"],
        "relay2": safety["relay2"],
        "led": safety["led"],
        "decision_source": safety["decision_source"],
        "health_score": score,
        "features": features,
        "safety_limits": limits,
        "effective_limits": safety["effective_limits"],
        "ai": insight,
    }


def accessible_system_filter(user: dict) -> tuple[str, tuple]:
    if user["role"] == "admin":
        return "1=1", ()
    return "systems.company_id=?", (user["company_id"],)


def systems_for_user(user: dict) -> list[dict]:
    where, params = accessible_system_filter(user)
    with get_db() as db:
        systems = rows_to_dicts(db.execute(
            f"""
            SELECT systems.*, companies.name AS company_name, areas.name AS area_name
            FROM systems
            JOIN companies ON companies.id=systems.company_id
            JOIN areas ON areas.id=systems.area_id
            WHERE {where}
            ORDER BY systems.id
            """,
            params,
        ).fetchall())
        physical_reading = latest_physical_reading(db)
        for system in systems:
            latest = row_to_dict(db.execute("SELECT * FROM readings WHERE system_id=? ORDER BY timestamp DESC LIMIT 1", (system["id"],)).fetchone())
            live_reading = project_physical_reading(db, physical_reading, system)
            system["latest_reading"] = live_reading or latest
            system["live_reading"] = live_reading
            system["history_profile"] = history_profile_for_system(system["id"])
            if live_reading:
                system["status"] = status_for_action(live_reading["action"])
                system["health_score"] = live_reading["health_score"]
    return systems


def system_detail(system_id: str, user: dict, range_name: str = "daily") -> dict:
    start = range_start(range_name)
    with get_db() as db:
        system = assert_system_access(db, system_id, user)
        readings = rows_to_dicts(db.execute("SELECT * FROM readings WHERE system_id=? AND timestamp>=? ORDER BY timestamp", (system_id, start)).fetchall())
        components = rows_to_dicts(db.execute("SELECT * FROM load_components WHERE system_id=? ORDER BY priority DESC", (system_id,)).fetchall())
        insights = rows_to_dicts(db.execute("SELECT * FROM ai_insights WHERE system_id=? AND timestamp>=? ORDER BY timestamp DESC LIMIT 10", (system_id, start)).fetchall())
        incidents = rows_to_dicts(db.execute("SELECT * FROM incidents WHERE system_id=? AND started_at>=? ORDER BY started_at DESC LIMIT 10", (system_id, start)).fetchall())
        notifications = rows_to_dicts(db.execute("SELECT * FROM notifications WHERE system_id=? AND timestamp>=? ORDER BY timestamp DESC LIMIT 10", (system_id, start)).fetchall())
        limits = safety_limits_for_system(db, system_id)
        live_reading = project_physical_reading(db, latest_physical_reading(db), system)
    features = compute_features(readings)
    summary = summarize_readings(readings)
    if live_reading:
        system["status"] = status_for_action(live_reading["action"])
        system["health_score"] = live_reading["health_score"]
    system["history_profile"] = history_profile_for_system(system["id"])
    return {
        "system": system,
        "range": range_name,
        "summary": summary,
        "readings": readings,
        "components": components,
        "features": features,
        "insights": insights,
        "incidents": incidents,
        "notifications": notifications,
        "safety_limits": limits,
        "live_reading": live_reading,
        "telemetry_source_system_id": DEFAULT_SYSTEM_ID,
    }


def areas_summary(user: dict, range_name: str = "daily") -> list[dict]:
    start = range_start(range_name)
    with get_db() as db:
        rows = rows_to_dicts(db.execute(
            """
            SELECT areas.*, COUNT(DISTINCT systems.id) AS systems_count,
                   AVG(readings.voltage) AS avg_voltage, AVG(readings.current) AS avg_current,
                   AVG(readings.health_score) AS avg_health
            FROM areas
            JOIN systems ON systems.area_id=areas.id
            LEFT JOIN readings ON readings.system_id=systems.id AND readings.timestamp>=?
            GROUP BY areas.id
            ORDER BY areas.name
            """,
            (start,),
        ).fetchall())
    return rows


def summarize_readings(readings: list[dict]) -> dict:
    if not readings:
        return {
            "readings_count": 0,
            "avg_voltage": 0,
            "avg_current": 0,
            "avg_temperature": 0,
            "avg_health": 0,
            "voltage_fluctuation": 0,
            "warning_count": 0,
            "critical_count": 0,
            "normal_count": 0,
        }
    count = len(readings)
    warning_count = sum(1 for row in readings if row["action"] == "SHED_P3")
    critical_count = sum(1 for row in readings if row["action"] == "SHED_ALL")
    voltages = [float(row["voltage"]) for row in readings]
    return {
        "readings_count": count,
        "avg_voltage": round(sum(voltages) / count, 2),
        "avg_current": round(sum(float(row["current"]) for row in readings) / count, 2),
        "avg_temperature": round(sum(float(row["temperature"]) for row in readings) / count, 2),
        "avg_health": round(sum(float(row["health_score"]) for row in readings) / count, 2),
        "voltage_fluctuation": round(pstdev(voltages) if len(voltages) > 1 else 0, 3),
        "warning_count": warning_count,
        "critical_count": critical_count,
        "normal_count": count - warning_count - critical_count,
    }


def csv_export(system_id: str, user: dict, range_name: str) -> str:
    detail = system_detail(system_id, user, range_name)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=["timestamp", "voltage", "current", "temperature", "humidity", "action", "anomaly", "reason", "health_score", "source"])
    writer.writeheader()
    for row in detail["readings"]:
        writer.writerow({key: row.get(key, "") for key in writer.fieldnames})
    return output.getvalue()

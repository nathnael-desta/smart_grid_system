from __future__ import annotations

from datetime import datetime, timedelta
from statistics import mean, pstdev

VOLTAGE_MIN, VOLTAGE_MAX = 180.0, 260.0
CURRENT_MAX = 4.5
TEMP_MAX = 40.0


def safety_decision(reading: dict) -> dict:
    reasons: list[str] = []
    voltage = float(reading["voltage"])
    current = float(reading["current"])
    temp = float(reading["temperature"])
    if voltage < VOLTAGE_MIN:
        reasons.append(f"Under-voltage: {voltage:.1f}V (min {VOLTAGE_MIN}V)")
    elif voltage > VOLTAGE_MAX:
        reasons.append(f"Over-voltage: {voltage:.1f}V (max {VOLTAGE_MAX}V)")
    if current > CURRENT_MAX:
        reasons.append(f"Over-current: {current:.1f}A (max {CURRENT_MAX}A)")
    if temp > TEMP_MAX:
        reasons.append(f"High temp: {temp:.1f}C (max {TEMP_MAX}C)")
    critical = current > CURRENT_MAX and temp > TEMP_MAX
    if critical:
        reasons.append("CRITICAL: Transformer stress - high load + ambient heat")
    if critical:
        action, led, relay1, relay2 = "SHED_ALL", "RED", "OFF", "OFF"
    elif reasons:
        action, led, relay1, relay2 = "SHED_P3", "YELLOW", "OFF", "ON"
    else:
        action, led, relay1, relay2 = "NONE", "GREEN", "ON", "ON"
    return {
        "anomaly": bool(reasons),
        "reason": "; ".join(reasons),
        "action": action,
        "led": led,
        "relay1": relay1,
        "relay2": relay2,
        "decision_source": "safety_governor",
    }


def compute_features(readings: list[dict]) -> dict:
    if not readings:
        return {
            "voltage_fluctuation": 0,
            "current_ramp_rate": 0,
            "temperature_rise_rate": 0,
            "average_current": 0,
            "predicted_current_60s": 0,
        }
    ordered = sorted(readings, key=lambda r: r["timestamp"])
    recent = ordered[-20:]
    voltages = [float(r["voltage"]) for r in recent]
    currents = [float(r["current"]) for r in recent]
    temps = [float(r["temperature"]) for r in recent]
    current_ramp = currents[-1] - currents[0] if len(currents) > 1 else 0
    temp_ramp = temps[-1] - temps[0] if len(temps) > 1 else 0
    predicted_current = max(0, currents[-1] + current_ramp * 0.25)
    return {
        "voltage_fluctuation": round(pstdev(voltages) if len(voltages) > 1 else 0, 3),
        "current_ramp_rate": round(current_ramp, 3),
        "temperature_rise_rate": round(temp_ramp, 3),
        "average_current": round(mean(currents), 3),
        "predicted_current_60s": round(predicted_current, 3),
    }


def health_score(reading: dict | None, features: dict | None = None) -> int:
    if not reading:
        return 100
    features = features or {}
    score = 100
    voltage = float(reading["voltage"])
    current = float(reading["current"])
    temp = float(reading["temperature"])
    if voltage < VOLTAGE_MIN:
        score -= min(35, int((VOLTAGE_MIN - voltage) / 2))
    if voltage > VOLTAGE_MAX:
        score -= min(35, int((voltage - VOLTAGE_MAX) / 2))
    if current > CURRENT_MAX:
        score -= min(35, int((current - CURRENT_MAX) * 12))
    if temp > TEMP_MAX:
        score -= min(30, int((temp - TEMP_MAX) * 3))
    score -= min(15, int(float(features.get("voltage_fluctuation", 0)) / 2))
    return max(0, min(100, score))


def risk_score(reading: dict, features: dict) -> float:
    voltage = float(reading["voltage"])
    current = float(reading["current"])
    temp = float(reading["temperature"])
    voltage_pressure = max(0, VOLTAGE_MIN - voltage, voltage - VOLTAGE_MAX) / 60
    current_pressure = max(0, current / CURRENT_MAX - 0.65)
    temp_pressure = max(0, temp / TEMP_MAX - 0.7)
    fluctuation = min(0.25, float(features.get("voltage_fluctuation", 0)) / 80)
    ramp = min(0.25, max(0, float(features.get("current_ramp_rate", 0))) / 8)
    return round(max(0, min(1, voltage_pressure + current_pressure + temp_pressure + fluctuation + ramp)), 2)


def bucket_start(days: int) -> str:
    return (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")

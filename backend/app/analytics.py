from __future__ import annotations

from datetime import datetime, timedelta
from statistics import mean, pstdev

DEFAULT_LIMITS = {
    "voltage_min": 180.0,
    "voltage_max": 260.0,
    "current_max": 4.5,
    "temperature_max": 40.0,
}

CURRENT_DERATING_START_TEMP = 30.0
CURRENT_DERATING_FULL_TEMP = 45.0
CURRENT_DERATING_MIN_FACTOR = 0.70


def normalized_limits(limits: dict | None = None) -> dict:
    merged = {**DEFAULT_LIMITS, **(limits or {})}
    return {key: float(value) for key, value in merged.items()}


def effective_limits_for_temperature(limits: dict, temperature: float) -> dict:
    effective = dict(limits)
    if temperature <= CURRENT_DERATING_START_TEMP:
        effective["current_max"] = limits["current_max"]
        return effective

    temp_span = CURRENT_DERATING_FULL_TEMP - CURRENT_DERATING_START_TEMP
    heat_ratio = min(1.0, (temperature - CURRENT_DERATING_START_TEMP) / temp_span)
    derating_factor = 1.0 - ((1.0 - CURRENT_DERATING_MIN_FACTOR) * heat_ratio)
    effective["current_max"] = round(limits["current_max"] * derating_factor, 3)
    return effective


def safety_decision(reading: dict, limits: dict | None = None) -> dict:
    limits = normalized_limits(limits)
    effective_limits = effective_limits_for_temperature(limits, float(reading["temperature"]))
    reasons: list[str] = []
    voltage = float(reading["voltage"])
    current = float(reading["current"])
    temp = float(reading["temperature"])
    if voltage < limits["voltage_min"]:
        reasons.append(f"Under-voltage: {voltage:.1f}V (min {limits['voltage_min']}V)")
    elif voltage > limits["voltage_max"]:
        reasons.append(f"Over-voltage: {voltage:.1f}V (max {limits['voltage_max']}V)")
    if current > effective_limits["current_max"]:
        reasons.append(f"Over-current: {current:.1f}A (max {effective_limits['current_max']}A at {temp:.1f}C)")
    if temp > limits["temperature_max"]:
        reasons.append(f"High temp: {temp:.1f}C (max {limits['temperature_max']}C)")
    critical = current > effective_limits["current_max"] and temp > limits["temperature_max"]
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
        "limits": limits,
        "effective_limits": effective_limits,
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


def health_score(reading: dict | None, features: dict | None = None, limits: dict | None = None) -> int:
    if not reading:
        return 100
    limits = normalized_limits(limits)
    features = features or {}
    score = 100
    voltage = float(reading["voltage"])
    current = float(reading["current"])
    temp = float(reading["temperature"])
    effective_limits = effective_limits_for_temperature(limits, temp)
    if voltage < limits["voltage_min"]:
        score -= min(35, int((limits["voltage_min"] - voltage) / 2))
    if voltage > limits["voltage_max"]:
        score -= min(35, int((voltage - limits["voltage_max"]) / 2))
    if current > effective_limits["current_max"]:
        score -= min(35, int((current - effective_limits["current_max"]) * 12))
    if temp > limits["temperature_max"]:
        score -= min(30, int((temp - limits["temperature_max"]) * 3))
    score -= min(15, int(float(features.get("voltage_fluctuation", 0)) / 2))
    return max(0, min(100, score))


def risk_score(reading: dict, features: dict, limits: dict | None = None) -> float:
    limits = normalized_limits(limits)
    voltage = float(reading["voltage"])
    current = float(reading["current"])
    temp = float(reading["temperature"])
    effective_limits = effective_limits_for_temperature(limits, temp)
    voltage_pressure = max(0, limits["voltage_min"] - voltage, voltage - limits["voltage_max"]) / 60
    current_pressure = max(0, current / effective_limits["current_max"] - 0.65)
    temp_pressure = max(0, temp / limits["temperature_max"] - 0.7)
    fluctuation = min(0.25, float(features.get("voltage_fluctuation", 0)) / 80)
    ramp = min(0.25, max(0, float(features.get("current_ramp_rate", 0))) / 8)
    return round(max(0, min(1, voltage_pressure + current_pressure + temp_pressure + fluctuation + ramp)), 2)


def bucket_start(days: int) -> str:
    return (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")

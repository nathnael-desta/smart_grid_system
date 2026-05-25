from __future__ import annotations

import json
import ssl
import urllib.request
from pathlib import Path

from .analytics import risk_score
from .config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL, OPENROUTER_MODEL


def local_agent_insight(reading: dict, features: dict, safety: dict, external: dict | None = None, limits: dict | None = None) -> dict:
    risk = risk_score(reading, features, limits)
    action = safety["action"]
    power_kw = float(reading.get("power_kw", (float(reading["voltage"]) * float(reading["current"])) / 1000))
    if action == "SHED_ALL":
        event_type = "critical_transformer_stress"
        recommendation = "Keep non-essential loads disconnected until current and temperature remain stable; use calculated power as demand context only."
    elif action == "SHED_P3":
        event_type = "priority_load_shed"
        recommendation = "Shed the lowest-priority load and monitor for escalation; voltage, current, and temperature remain the control criteria."
    elif risk >= 0.65:
        event_type = "forecasted_overload_risk"
        recommendation = "Prepare demand response; calculated power supports demand awareness but should not mask voltage or current stress."
    elif features.get("voltage_fluctuation", 0) > 8:
        event_type = "voltage_fluctuation"
        recommendation = "Inspect supply quality and compare neighboring deployments; power is secondary to voltage stability here."
    else:
        event_type = "normal_operation"
        recommendation = "No intervention required; keep using power as a demand indicator, not a relay trip authority."
    weather = f" External context: {external.get('summary')}." if external and external.get("summary") else ""
    summary = (
        f"{event_type.replace('_', ' ').title()} detected for {reading['system_id']} with calculated demand near {power_kw:.2f} kW and risk score {risk:.2f}. "
        f"Voltage protects supply quality, current protects load stress, temperature protects thermal stress, and power is demand context rather than an independent hard trip.{weather}"
    )
    notify = []
    if action == "SHED_ALL":
        notify = ["in_app", "mock_sms", "mock_call"]
    elif action == "SHED_P3" or risk >= 0.65:
        notify = ["in_app", "mock_sms"]
    return {
        "event_type": event_type,
        "risk_score": risk,
        "summary": summary,
        "recommendation": recommendation,
        "notification_plan": notify,
        "source": "local_agent",
    }


def openrouter_summary(reading: dict, features: dict, safety: dict, local: dict) -> dict:
    if not OPENROUTER_API_KEY:
        return local
    prompt = (
        "You are an industrial smart-grid operations assistant. "
        "Write a concise system-health insight in no more than two sentences. "
        "Mention that voltage protects supply quality, current protects load stress, temperature protects thermal stress, and calculated power is demand context rather than an independent hard trip. "
        "Never override the safety governor.\n"
        f"Reading: {reading}\nFeatures: {features}\nSafety governor: {safety}\nLocal insight: {local}"
    )
    body = json.dumps({
        "model": OPENROUTER_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "max_tokens": 180,
        "reasoning": {"exclude": True},
    }).encode()
    req = urllib.request.Request(
        f"{OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:5173",
            "X-Title": "ELPA Smart Grid Demo",
        },
        method="POST",
    )
    try:
        context = None
        for cafile in ["/etc/ssl/cert.pem", "/opt/homebrew/etc/openssl@3/cert.pem"]:
            if Path(cafile).exists():
                context = ssl.create_default_context(cafile=cafile)
                break
        with urllib.request.urlopen(req, timeout=20, context=context) as resp:
            data = json.loads(resp.read().decode())
        content = data["choices"][0]["message"].get("content")
        if content:
            local["summary"] = content.strip()
            local["source"] = "openrouter"
    except Exception:
        local["source"] = "local_agent_openrouter_failed"
    return local

from __future__ import annotations

import json
import ssl
import urllib.request
from pathlib import Path

from .analytics import risk_score
from .config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL, OPENROUTER_MODEL


def openrouter_chat(messages: list[dict], max_tokens: int = 700, temperature: float = 0.25) -> str:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")
    body = json.dumps({
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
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
    context = None
    for cafile in ["/etc/ssl/cert.pem", "/opt/homebrew/etc/openssl@3/cert.pem"]:
        if Path(cafile).exists():
            context = ssl.create_default_context(cafile=cafile)
            break
    with urllib.request.urlopen(req, timeout=30, context=context) as resp:
        data = json.loads(resp.read().decode())
    content = data["choices"][0]["message"].get("content")
    if not content:
        raise RuntimeError("OpenRouter returned an empty response")
    return content.strip()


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
        "You are an industrial smart-grid assistant. "
        "Write a concise system-health insight in no more than two sentences. "
        "Mention that voltage protects supply quality, current protects load stress, temperature protects thermal stress, and calculated power is demand context rather than an independent hard trip. "
        "Never override the safety governor.\n"
        f"Reading: {reading}\nFeatures: {features}\nSafety governor: {safety}\nLocal insight: {local}"
    )
    try:
        content = openrouter_chat([{"role": "user", "content": prompt}], max_tokens=180, temperature=0.2)
        if content:
            local["summary"] = content
            local["source"] = "openrouter"
    except Exception:
        local["source"] = "local_agent_openrouter_failed"
    return local


def grid_chat_response(context: dict, messages: list[dict]) -> str:
    system_prompt = (
        "You are the ELPA smart-grid chat assistant. "
        "Use the provided telemetry context as your source of truth. The context includes seeded mock scenario data, rolling live prototype readings, safety limits, calculated features, incidents, notifications, and prior AI insight records. "
        "Explain behavior in clear natural language for operators or clients. "
        "The required_data_summary and computed_briefing fields are the primary summary of the actual data; use them before anything else. "
        "When a date range is provided, summarize what the readings did inside that window, not what the date range means. "
        "If readings_count is greater than zero, include concrete telemetry values from computed_briefing: readings count, normal/warning/critical/anomaly counts, voltage/current/temperature averages or ranges, and the worst affected system when available. "
        "The normal, warning, critical, and anomaly values are reading counts, not counts of systems. "
        "Summarize voltage quality, current/load stress, thermal stress, relay/shed behavior, anomalies, and whether the system appears stable, warning, or critical. "
        "Never answer with a generic explanation of what telemetry data is. "
        "Do not invent readings or policies outside the context. If the range has little or no data, say that plainly and explain what can still be inferred. "
        "The deterministic safety governor is the final authority for relay control; never claim that the chat model trips relays directly. "
        "Keep answers concise, conversational, and useful. Prefer one short summary followed by practical next steps when appropriate. "
        "Do not use markdown headings, tables, or bold syntax; write plain text that reads well inside a compact chat window."
    )
    context_message = (
        "Telemetry context JSON. Summarize the actual data, especially computed_briefing:\n"
        f"{json.dumps(context, default=str, indent=2)}"
    )
    clean_messages = [
        {"role": item.get("role"), "content": str(item.get("content", ""))[:2000]}
        for item in messages[-10:]
        if item.get("role") in {"user", "assistant"} and item.get("content")
    ]
    return openrouter_chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": context_message},
            *clean_messages,
        ],
        max_tokens=620,
        temperature=0.25,
    )

"""
FastAPI backend for Smart Power Outage & Grid Health Monitoring System.
Receives real-time sensor data from ESP32 via WebSocket,
runs anomaly detection, and can send commands back.
"""
from __future__ import annotations

import json
import asyncio
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Grid Health Monitor")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Data Models ---

class SensorReading(BaseModel):
    voltage: float
    current: float
    temperature: float
    humidity: float
    timestamp: Optional[str] = None


class GridState(BaseModel):
    latest: Optional[SensorReading] = None
    anomaly: bool = False
    anomaly_reason: str = ""
    relay1_state: str = "ON"
    relay2_state: str = "ON"
    readings_count: int = 0


grid = GridState()
connected_devices: dict[str, WebSocket] = {}

# --- Simple Anomaly Detection ---

VOLTAGE_MIN, VOLTAGE_MAX = 180.0, 260.0
CURRENT_MAX = 4.5
TEMP_MAX = 40.0

def check_anomaly(reading: SensorReading) -> tuple[bool, str]:
    reasons = []
    if reading.voltage < VOLTAGE_MIN:
        reasons.append(f"Under-voltage: {reading.voltage:.1f}V (min {VOLTAGE_MIN}V)")
    elif reading.voltage > VOLTAGE_MAX:
        reasons.append(f"Over-voltage: {reading.voltage:.1f}V (max {VOLTAGE_MAX}V)")
    if reading.current > CURRENT_MAX:
        reasons.append(f"Over-current: {reading.current:.1f}A (max {CURRENT_MAX}A)")
    if reading.temperature > TEMP_MAX:
        reasons.append(f"High temp: {reading.temperature:.1f}°C (max {TEMP_MAX}°C)")
    if reading.current > CURRENT_MAX and reading.temperature > TEMP_MAX:
        reasons.append("CRITICAL: Transformer stress — high load + ambient heat")
    return bool(reasons), "; ".join(reasons)

# --- WebSocket Endpoint ---

@app.websocket("/ws/esp32")
async def websocket_esp32(ws: WebSocket):
    await ws.accept()
    device_id = f"esp32-{id(ws)}"
    connected_devices[device_id] = ws
    print(f"[+] Device connected: {device_id}")

    try:
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                parts = raw.strip().split(",")
                if len(parts) == 4:
                    data = {
                        "voltage": float(parts[0]),
                        "current": float(parts[1]),
                        "temperature": float(parts[2]),
                        "humidity": float(parts[3]),
                    }
                else:
                    await ws.send_text(json.dumps({"error": "bad format"}))
                    continue

            try:
                reading = SensorReading(
                    voltage=data["voltage"],
                    current=data["current"],
                    temperature=data["temperature"],
                    humidity=data["humidity"],
                    timestamp=datetime.now().isoformat(),
                )
            except (KeyError, ValueError) as e:
                print(f"[!] Bad reading data: {e}")
                await ws.send_text(json.dumps({"error": "bad data"}))
                continue

            grid.latest = reading
            grid.readings_count += 1

            is_anomaly, reason = check_anomaly(reading)
            grid.anomaly = is_anomaly
            grid.anomaly_reason = reason

            response = {
                "status": "ok",
                "readings_count": grid.readings_count,
                "anomaly": is_anomaly,
                "reason": reason,
                "action": "NONE",
            }

            if is_anomaly and "CRITICAL" in reason:
                response["action"] = "SHED_ALL"
                response["relay1"] = "OFF"
                response["relay2"] = "OFF"
                response["buzzer"] = 2
                response["led"] = "RED"
                grid.relay1_state = "OFF"
                grid.relay2_state = "OFF"
                print(f"[RED] CRITICAL → SHED_ALL: {reason}")
            elif is_anomaly:
                response["action"] = "SHED_P3"
                response["relay1"] = "OFF"
                response["led"] = "YELLOW"
                grid.relay1_state = "OFF"
                print(f"[YELLOW] WARNING → SHED_P3: {reason}")
            else:
                response["action"] = "NONE"
                response["led"] = "GREEN"
                grid.relay1_state = "ON"
                grid.relay2_state = "ON"
                print(f"[GREEN] NORMAL")

            await ws.send_text(json.dumps(response))

            if grid.readings_count % 10 == 0:
                print(f"[i] Reading #{grid.readings_count}: "
                      f"V={reading.voltage:.1f} I={reading.current:.1f} "
                      f"T={reading.temperature:.1f} H={reading.humidity:.1f} "
                      f"{'⚠ ' + reason if is_anomaly else '✓ Normal'}")

    except WebSocketDisconnect:
        print(f"[-] Device disconnected: {device_id}")
        connected_devices.pop(device_id, None)

# --- REST Endpoints ---

@app.get("/")
def root():
    return {"service": "Grid Health Monitor", "status": "running"}


@app.get("/status")
def get_status():
    return {
        "latest_reading": grid.latest.model_dump() if grid.latest else None,
        "anomaly": grid.anomaly,
        "anomaly_reason": grid.anomaly_reason,
        "relay1_state": grid.relay1_state,
        "relay2_state": grid.relay2_state,
        "readings_count": grid.readings_count,
        "connected_devices": len(connected_devices),
    }

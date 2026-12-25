from __future__ import annotations

import json
from datetime import datetime

from fastapi import Depends, FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from .app.auth import current_user, require_admin
from .app.db import get_db
from .app.schema import CustomerCreate, GridChatRequest, GridState, LoginRequest, PasswordResetConfirm, PasswordResetRequest, SafetyLimits, SensorReading
from .app.seed import seed_demo
from .app.services import (
    areas_summary,
    authenticate,
    chat_with_grid_ai,
    confirm_reset,
    create_customer,
    csv_export,
    ensure_system_access,
    process_reading,
    request_reset,
    system_detail,
    systems_for_user,
    update_safety_limits,
)

app = FastAPI(title="ELPA Smart Grid AI Platform")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

grid = GridState()
connected_devices: dict[str, WebSocket] = {}
shed_latches: dict[str, dict] = {}


@app.on_event("startup")
def startup() -> None:
    seed_demo()


@app.get("/")
def root():
    return {"service": "ELPA Smart Grid AI Platform", "status": "running"}


@app.post("/auth/login")
def login(body: LoginRequest):
    return authenticate(body.email, body.password)


@app.get("/auth/me")
def me(user: dict = Depends(current_user)):
    return user


@app.post("/auth/password-reset/request")
def password_reset_request(body: PasswordResetRequest):
    return request_reset(body.email)


@app.post("/auth/password-reset/confirm")
def password_reset_confirm(body: PasswordResetConfirm):
    return confirm_reset(body.token, body.new_password)


@app.post("/admin/customers")
def admin_create_customer(body: CustomerCreate, user: dict = Depends(require_admin)):
    return create_customer(
        body.account_name,
        body.contact_name,
        body.phone,
        body.email,
        body.password,
        [item.model_dump() for item in body.systems],
    )


@app.get("/admin/areas")
def admin_areas(range: str = "daily", user: dict = Depends(require_admin)):
    return areas_summary(user, range)


@app.get("/systems")
def systems(user: dict = Depends(current_user)):
    return systems_for_user(user)


@app.get("/systems/{system_id}")
def get_system(system_id: str, range: str = "daily", user: dict = Depends(current_user)):
    return system_detail(system_id, user, range)


@app.patch("/systems/{system_id}/safety-limits")
def patch_safety_limits(system_id: str, body: SafetyLimits, user: dict = Depends(require_admin)):
    return update_safety_limits(system_id, user, body.model_dump())


@app.get("/systems/{system_id}/export.csv")
def export_system(system_id: str, range: str = "daily", user: dict = Depends(current_user)):
    return Response(csv_export(system_id, user, range), media_type="text/csv")


@app.post("/ai/chat")
def grid_ai_chat(body: GridChatRequest, user: dict = Depends(current_user)):
    return chat_with_grid_ai(body.model_dump(), user)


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


@app.get("/systems/{system_id}/latch")
def get_latch(system_id: str, user: dict = Depends(current_user)):
    ensure_system_access(system_id, user)
    latch = shed_latches.get(system_id)
    if latch:
        return {"latched": True, **latch}
    return {"latched": False}


@app.post("/systems/{system_id}/reset")
def reset_latch(system_id: str, user: dict = Depends(current_user)):
    ensure_system_access(system_id, user)
    shed_latches.pop(system_id, None)
    with get_db() as db:
        db.execute("UPDATE systems SET status='NORMAL' WHERE id=?", (system_id,))
        db.execute("UPDATE load_components SET state='ON', current_kw=rated_kw*0.65 WHERE system_id=?", (system_id,))
    return {"status": "reset", "system_id": system_id}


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
                if len(parts) != 4:
                    await ws.send_text(json.dumps({"error": "bad format"}))
                    continue
                data = {"voltage": float(parts[0]), "current": float(parts[1]), "temperature": float(parts[2]), "humidity": float(parts[3])}
            try:
                reading = SensorReading(**data)
            except Exception as exc:
                await ws.send_text(json.dumps({"error": f"bad data: {exc}"}))
                continue
            response = process_reading(reading.model_dump(), source="live")
            system_id = response.get("system_id", "SYS-HW-001")

            severity = {"NONE": 0, "SHED_P3": 1, "SHED_ALL": 2}
            new_sev = severity.get(response["action"], 0)
            current_latch = shed_latches.get(system_id)
            latch_sev = severity.get(current_latch["action"], 0) if current_latch else 0

            if new_sev >= latch_sev and new_sev > 0:
                shed_latches[system_id] = {
                    "action": response["action"],
                    "reason": response["reason"],
                    "latched_at": datetime.utcnow().isoformat(timespec="seconds"),
                }
            elif current_latch:
                latch = current_latch
                response["action"] = latch["action"]
                response["reason"] = f"LATCHED: {latch['reason']}"
                response["anomaly"] = True
                response["led"] = "RED" if latch["action"] == "SHED_ALL" else "YELLOW"
                response["relay1"] = "OFF"
                response["relay2"] = "OFF" if latch["action"] == "SHED_ALL" else "ON"
                with get_db() as db:
                    status = "CRITICAL" if latch["action"] == "SHED_ALL" else "WARNING"
                    db.execute("UPDATE systems SET status=? WHERE id=?", (status, system_id))
                    if latch["action"] == "SHED_ALL":
                        db.execute("UPDATE load_components SET state='OFF', current_kw=0 WHERE system_id=?", (system_id,))
                    else:
                        db.execute("UPDATE load_components SET state=CASE WHEN priority=3 THEN 'OFF' ELSE 'ON' END, current_kw=CASE WHEN priority=3 THEN 0 ELSE rated_kw*0.60 END WHERE system_id=?", (system_id,))

            response["latched"] = system_id in shed_latches

            grid.latest = reading
            grid.readings_count += 1
            grid.anomaly = bool(response["anomaly"])
            grid.anomaly_reason = response["reason"]
            grid.relay1_state = response["relay1"]
            grid.relay2_state = response["relay2"]
            response["readings_count"] = grid.readings_count
            print(f"[{response['led']}] {response['action']}: {response['reason'] or 'Normal'}")
            await ws.send_text(json.dumps(response))
    except WebSocketDisconnect:
        print(f"[-] Device disconnected: {device_id}")
        connected_devices.pop(device_id, None)

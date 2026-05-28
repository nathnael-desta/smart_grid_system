from __future__ import annotations

from pydantic import BaseModel


class LoginRequest(BaseModel):
    email: str
    password: str


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str


class CustomerCreate(BaseModel):
    account_name: str
    contact_name: str
    phone: str
    email: str
    password: str = "client123"
    systems: list["SystemCreate"] = []


class SystemCreate(BaseModel):
    system_id: str
    name: str
    latitude: float
    longitude: float
    area_id: int | None = None


class SensorReading(BaseModel):
    voltage: float
    current: float
    temperature: float
    humidity: float
    system_id: str | None = None
    timestamp: str | None = None


class SafetyLimits(BaseModel):
    voltage_min: float
    voltage_max: float
    current_max: float
    temperature_max: float


class ChatMessage(BaseModel):
    role: str
    content: str


class GridChatRequest(BaseModel):
    messages: list[ChatMessage]
    system_id: str | None = None
    range: str = "daily"
    start_date: str | None = None
    end_date: str | None = None


class GridState(BaseModel):
    latest: SensorReading | None = None
    anomaly: bool = False
    anomaly_reason: str = ""
    relay1_state: str = "ON"
    relay2_state: str = "ON"
    readings_count: int = 0

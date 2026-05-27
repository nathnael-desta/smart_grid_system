from __future__ import annotations

DEFAULT_HISTORY_PROFILE = "Physical prototype"

HISTORY_PROFILES = {
    "SYS-HW-001": DEFAULT_HISTORY_PROFILE,
    "SYS-MOCK-102": "Historically bad feeder",
    "SYS-MOCK-203": "Okay system with evening stress",
    "SYS-MOCK-304": "Healthy baseline",
    "SYS-MOCK-405": "Heat-sensitive industrial load",
}


def history_profile_for_system(system_id: str) -> str:
    return HISTORY_PROFILES.get(system_id, "Customer deployment")

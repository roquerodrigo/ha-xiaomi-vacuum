"""Attributes of the vacuum entity."""

from typing import TypedDict


class VacuumAttributes(TypedDict):
    """Diagnostic attributes exposed under the integration's domain key."""

    status_code: int | None
    status: str | None
    fault_code: int | None
    cleaning_area: float | None
    cleaning_time: int | None
    last_clean_time: int | None
    mop_water_level: int | None
    charging_state: str | None
    room_information_raw: str | None

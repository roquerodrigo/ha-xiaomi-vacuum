"""Dock working-status sensor for xiaomi_vacuum."""

from __future__ import annotations

import json
from typing import TypedDict

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory

from ..entity import XiaomiVacuumEntity  # noqa: TID252


class _StationStatus(TypedDict):
    """The integer fields of the dock's working-status payload."""

    mode: int | None
    runtime: int | None
    total_time: int | None


def _decode(raw: str | None) -> _StationStatus | None:
    """Decode ``{"mode": ..., "runtime": ..., "total_time": ...}``, or None."""
    if not raw:
        return None
    try:
        payload = json.loads(raw)
    except ValueError, TypeError:
        return None
    if not isinstance(payload, dict):
        return None
    mode, runtime, total_time = (
        value if type(value := payload.get(key)) is int else None
        for key in ("mode", "runtime", "total_time")
    )
    return _StationStatus(mode=mode, runtime=runtime, total_time=total_time)


class XiaomiVacuumStationStatusSensor(XiaomiVacuumEntity, SensorEntity):
    """
    Working mode the auto-wash dock reports, as the raw code.

    Xiaomi publishes no table for the mode: 0 was observed with the dock idle
    and 3 while it washed the mop. The code is shown as is so the dock's steps
    can be followed next to the vacuum status.
    """

    _attr_translation_key = "station_status"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_station_status"

    @property
    def native_value(self) -> int | None:
        """Return the dock's working mode code."""
        status = _decode(self.coordinator.data.get("station_status"))
        return status["mode"] if status else None

    @property
    def extra_state_attributes(self) -> dict[str, int | None]:
        """Expose the other counters of the payload."""
        status = _decode(self.coordinator.data.get("station_status"))
        return {
            "runtime": status["runtime"] if status else None,
            "total_time": status["total_time"] if status else None,
        }

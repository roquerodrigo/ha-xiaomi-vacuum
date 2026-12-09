"""Current map (floor) sensor."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity

from ..entity import XiaomiVacuumEntity  # noqa: TID252


class XiaomiVacuumCurrentMapSensor(XiaomiVacuumEntity, SensorEntity):
    """Id of the map the robot is on, which follows the floor it was placed on."""

    _attr_translation_key = "current_map"

    @property
    def unique_id(self) -> str:
        """Return a stable unique id derived from the translation key."""
        return f"{self.coordinator.config_entry.entry_id}_{self._attr_translation_key}"

    @property
    def native_value(self) -> int | None:
        """Return the map id the room information reports, or None when unknown."""
        return self.coordinator.spec.current_map_id(self.coordinator.data)

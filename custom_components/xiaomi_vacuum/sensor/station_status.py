"""Dock working-status sensor for xiaomi_vacuum."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory

from ..entities import XiaomiVacuumEntity


class XiaomiVacuumStationStatusSensor(XiaomiVacuumEntity, SensorEntity):
    """
    Working mode the auto-wash dock reports, as the raw code.

    Xiaomi publishes no table for the mode: 0 was observed with the dock idle
    and 3 while it washed the mop. The code is shown as is so the dock's steps
    can be followed next to the vacuum status.
    """

    _attr_translation_key = "station_status"
    _attr_icon = "mdi:home-import-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_station_status"

    @property
    def native_value(self) -> int | None:
        """Return the dock's working mode code."""
        status = self.coordinator.data.station_status
        return status.mode if status else None

    @property
    def extra_state_attributes(self) -> dict[str, int | None]:
        """Expose the other counters of the payload."""
        status = self.coordinator.data.station_status
        return {
            "runtime": status.runtime if status else None,
            "total_time": status.total_time if status else None,
        }

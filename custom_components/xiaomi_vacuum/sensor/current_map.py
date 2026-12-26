"""Current map (floor) sensor."""

from homeassistant.components.sensor import SensorEntity

from ..entities import XiaomiVacuumEntity


class XiaomiVacuumCurrentMapSensor(XiaomiVacuumEntity, SensorEntity):
    """Id of the map the robot is on, which follows the floor it was placed on."""

    _attr_translation_key = "current_map"
    _attr_icon = "mdi:layers-outline"

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_current_map"

    @property
    def native_value(self) -> int | None:
        """Return the map id the room information reports, or None when unknown."""
        return self.spec.current_map_id(self.coordinator.data.room_information)

"""Battery level sensor for xiaomi_vacuum."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE

from ..entities import XiaomiVacuumEntity


class XiaomiVacuumBatterySensor(XiaomiVacuumEntity, SensorEntity):
    """Battery level sensor for the vacuum."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_battery"

    @property
    def native_value(self) -> int | None:
        """Return battery level 0-100."""
        return self.coordinator.data.battery_level

    @property
    def extra_state_attributes(self) -> dict[str, bool | str | None] | None:
        """Expose whether the battery is currently charging."""
        charging_state = self.coordinator.data.charging_state
        if charging_state is None:
            return None
        slug = self.spec.charging_state_slugs.get(charging_state)
        return {
            "charging": slug == "charging",
            "charging_state": slug,
        }

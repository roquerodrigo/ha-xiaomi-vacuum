"""Shared base for sensors that show one Unix timestamp property."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, ClassVar

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from ..entities import XiaomiVacuumEntity

if TYPE_CHECKING:
    from ..spec import Property


class _XiaomiVacuumTimestampSensor(XiaomiVacuumEntity, SensorEntity):
    """A Unix timestamp read from the polled state."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _property_name: ClassVar[Property]

    @property
    def unique_id(self) -> str:
        """Return a stable unique id derived from the translation key."""
        return f"{self.coordinator.config_entry.entry_id}_{self._attr_translation_key}"

    @property
    def native_value(self) -> datetime | None:
        """Return the moment, or None when unknown."""
        value = self._read(self._property_name)
        if value is None or value <= 0:
            return None
        return datetime.fromtimestamp(value, UTC)

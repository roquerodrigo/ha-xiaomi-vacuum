"""Shared base for consumable remaining-life sensors."""

from typing import TYPE_CHECKING, ClassVar

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE

from ..entities import XiaomiVacuumEntity

if TYPE_CHECKING:
    from ..spec import Property


class _XiaomiVacuumLifeSensor(XiaomiVacuumEntity, SensorEntity):
    """Remaining-life percentage of a consumable (MIoT life-level property)."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    _property_name: ClassVar[Property]

    @property
    def unique_id(self) -> str:
        """Return a stable unique id derived from the translation key."""
        return f"{self.coordinator.config_entry.entry_id}_{self._attr_translation_key}"

    @property
    def native_value(self) -> int | None:
        """Return the remaining life 0-100, or None when unknown."""
        return self._read(self._property_name)

"""Mop-wash time interval number entity."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime

from ..entities import XiaomiVacuumEntity
from ..spec import Property


class XiaomiVacuumMopWashTimeIntervalNumber(XiaomiVacuumEntity, NumberEntity):
    """Minutes of mopping between two mop washes when washing by time."""

    _attr_translation_key = "mop_wash_time_interval"
    _attr_icon = "mdi:timer-sync"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0
    _attr_native_max_value = 255
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_mop_wash_time_interval"

    @property
    def native_value(self) -> int | None:
        """Return the current interval, or None when unknown."""
        return self.coordinator.data.mop_wash_time_interval

    async def async_set_native_value(self, value: float) -> None:
        """Set the interval, showing it at once."""
        minutes = round(value)
        await self._async_command(
            self._api.async_set_property(
                Property.MOP_WASH_TIME_INTERVAL, value=minutes
            ),
            mop_wash_time_interval=minutes,
        )

"""Current-job cleaning-time sensor."""

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfTime

from ..spec import Property
from .property_base import _XiaomiVacuumPropertySensor


class XiaomiVacuumCleaningTimeSensor(_XiaomiVacuumPropertySensor):
    """Duration of the current job; keeps the last job's value once docked."""

    _attr_translation_key = "cleaning_time"
    _attr_icon = "mdi:timer-outline"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT

    _property_name = Property.CLEANING_TIME

    @property
    def native_value(self) -> float | None:
        """Return the duration in seconds, whatever unit the model counts in."""
        value = super().native_value
        if value is None:
            return None
        return value * self.spec.cleaning_time_unit_seconds

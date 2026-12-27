"""Last-clean duration sensor."""

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import UnitOfTime

from ..spec import Property
from .property_base import _XiaomiVacuumPropertySensor


class XiaomiVacuumLastCleanDurationSensor(_XiaomiVacuumPropertySensor):
    """Time spent cleaning by the last recorded clean."""

    _attr_translation_key = "last_clean_duration"
    _attr_icon = "mdi:timer-outline"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_unit_of_measurement = UnitOfTime.MINUTES

    _property_name = Property.LAST_CLEAN_DURATION

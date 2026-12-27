"""Last-clean area sensor."""

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import UnitOfArea

from ..spec import Property
from .property_base import _XiaomiVacuumPropertySensor


class XiaomiVacuumLastCleanAreaSensor(_XiaomiVacuumPropertySensor):
    """Area cleaned by the last recorded clean."""

    _attr_translation_key = "last_clean_area"
    _attr_icon = "mdi:texture-box"
    _attr_device_class = SensorDeviceClass.AREA
    _attr_native_unit_of_measurement = UnitOfArea.SQUARE_METERS

    _property_name = Property.LAST_CLEAN_AREA

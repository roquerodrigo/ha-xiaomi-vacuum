"""Current-job cleaned-area sensor."""

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfArea

from ..spec import Property
from .property_base import _XiaomiVacuumPropertySensor


class XiaomiVacuumCleaningAreaSensor(_XiaomiVacuumPropertySensor):
    """Area cleaned by the current job; keeps the last job's value once docked."""

    _attr_translation_key = "cleaning_area"
    _attr_icon = "mdi:texture-box"
    _attr_device_class = SensorDeviceClass.AREA
    _attr_native_unit_of_measurement = UnitOfArea.SQUARE_METERS
    _attr_state_class = SensorStateClass.MEASUREMENT

    _property_name = Property.CLEANING_AREA

    @property
    def native_value(self) -> float | None:
        """Return the area in square metres, whatever unit the model counts in."""
        value = super().native_value
        scale = self.spec.cleaning_area_per_square_meter
        if value is None or scale is None:
            return None
        return value / scale

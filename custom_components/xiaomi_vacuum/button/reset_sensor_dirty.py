"""Sensor-cleaning reset button."""

from homeassistant.const import EntityCategory

from .action_base import _XiaomiVacuumActionButton


class XiaomiVacuumResetSensorDirtyButton(_XiaomiVacuumActionButton):
    """Restart the sensor-cleaning countdown after wiping the sensors."""

    _attr_translation_key = "reset_sensor_dirty"
    _attr_icon = "mdi:eye-refresh-outline"
    _attr_entity_category = EntityCategory.CONFIG
    _action_name = "reset_sensor_dirty"

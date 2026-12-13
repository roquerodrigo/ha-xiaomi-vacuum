"""Sensor-cleaning hours-left sensor."""

from __future__ import annotations

from ..spec import Property  # noqa: TID252
from .time_left_base import _XiaomiVacuumTimeLeftSensor


class XiaomiVacuumSensorDirtyTimeLeftSensor(_XiaomiVacuumTimeLeftSensor):
    """Hours left before the cliff and wall sensors are due for a wipe."""

    _attr_translation_key = "sensor_dirty_time_left"
    _property_name = Property.SENSOR_DIRTY_TIME_LEFT

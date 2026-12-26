"""Mop hours-left sensor."""

from ..spec import Property
from .time_left_base import _XiaomiVacuumTimeLeftSensor


class XiaomiVacuumMopTimeLeftSensor(_XiaomiVacuumTimeLeftSensor):
    """Hours left on the mop pads."""

    _attr_translation_key = "mop_time_left"
    _attr_icon = "mdi:timer-sand"

    _property_name = Property.MOP_TIME_LEFT

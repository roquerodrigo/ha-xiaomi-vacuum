"""Filter hours-left sensor."""

from ..spec import Property
from .time_left_base import _XiaomiVacuumTimeLeftSensor


class XiaomiVacuumFilterTimeLeftSensor(_XiaomiVacuumTimeLeftSensor):
    """Hours left on the dust-bin filter."""

    _attr_translation_key = "filter_time_left"
    _attr_icon = "mdi:timer-sand"

    _property_name = Property.FILTER_TIME_LEFT

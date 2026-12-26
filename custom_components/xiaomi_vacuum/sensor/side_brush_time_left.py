"""Side-brush hours-left sensor."""

from ..spec import Property
from .time_left_base import _XiaomiVacuumTimeLeftSensor


class XiaomiVacuumSideBrushTimeLeftSensor(_XiaomiVacuumTimeLeftSensor):
    """Hours left on the side brush."""

    _attr_translation_key = "side_brush_time_left"
    _attr_icon = "mdi:timer-sand"

    _property_name = Property.SIDE_BRUSH_TIME_LEFT

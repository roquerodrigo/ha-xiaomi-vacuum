"""Main-brush remaining-life sensor."""

from ..spec import Property
from .life_base import _XiaomiVacuumLifeSensor


class XiaomiVacuumMainBrushLifeSensor(_XiaomiVacuumLifeSensor):
    """Remaining life of the main cleaning brush."""

    _attr_translation_key = "main_brush_life"
    _attr_icon = "mdi:broom"

    _property_name = Property.MAIN_BRUSH_LIFE

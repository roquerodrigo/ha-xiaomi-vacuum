"""Carpet-boost switch."""

from ..spec import Property
from .base import _XiaomiVacuumSwitch


class XiaomiVacuumCarpetBoostSwitch(_XiaomiVacuumSwitch):
    """Raises suction automatically on carpets."""

    _attr_translation_key = "carpet_boost"
    _attr_icon = "mdi:rug"

    _property_name = Property.CARPET_BOOST

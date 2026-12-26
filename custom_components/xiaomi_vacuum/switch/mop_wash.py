"""Mop wash switch."""

from ..spec import Property
from .base import _XiaomiVacuumSwitch


class XiaomiVacuumMopWashSwitch(_XiaomiVacuumSwitch):
    """Washes the mop pads at the dock during a mopping job."""

    _attr_translation_key = "mop_wash"
    _attr_icon = "mdi:water-sync"

    _property_name = Property.MOP_WASH

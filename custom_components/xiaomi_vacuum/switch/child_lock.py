"""Child-lock switch."""

from ..spec import Property
from .base import _XiaomiVacuumSwitch


class XiaomiVacuumChildLockSwitch(_XiaomiVacuumSwitch):
    """Locks the robot's physical buttons."""

    _attr_translation_key = "child_lock"
    _attr_icon = "mdi:lock"

    _property_name = Property.CHILD_LOCK

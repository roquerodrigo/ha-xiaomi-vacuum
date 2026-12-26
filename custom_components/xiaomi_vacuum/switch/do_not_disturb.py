"""Do-not-disturb switch."""

from ..spec import Property
from .base import _XiaomiVacuumSwitch


class XiaomiVacuumDoNotDisturbSwitch(_XiaomiVacuumSwitch):
    """Keeps the robot quiet during the quiet hours set in Mi Home."""

    _attr_translation_key = "do_not_disturb"
    _attr_icon = "mdi:minus-circle"

    _property_name = Property.DO_NOT_DISTURB

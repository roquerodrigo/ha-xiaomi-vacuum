"""Mop-wash start button."""

from .action_base import _XiaomiVacuumActionButton


class XiaomiVacuumStartMopWashButton(_XiaomiVacuumActionButton):
    """Start washing the mop pads in the dock."""

    _attr_translation_key = "start_mop_wash"
    _attr_icon = "mdi:water-sync"

    _action_name = "start_mop_wash"

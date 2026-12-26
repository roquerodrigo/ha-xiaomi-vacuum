"""Mop-wash stop button."""

from .action_base import _XiaomiVacuumActionButton


class XiaomiVacuumStopMopWashButton(_XiaomiVacuumActionButton):
    """Stop washing the mop pads."""

    _attr_translation_key = "stop_mop_wash"
    _attr_icon = "mdi:water-off"

    _action_name = "stop_mop_wash"

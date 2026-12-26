"""Mop-drying stop button."""

from .action_base import _XiaomiVacuumActionButton


class XiaomiVacuumStopDryButton(_XiaomiVacuumActionButton):
    """Stop drying the mop pads."""

    _attr_translation_key = "stop_dry"
    _attr_icon = "mdi:fan-off"

    _action_name = "stop_dry"

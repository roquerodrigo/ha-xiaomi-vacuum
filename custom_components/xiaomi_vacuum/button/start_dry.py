"""Mop-drying start button."""

from .action_base import _XiaomiVacuumActionButton


class XiaomiVacuumStartDryButton(_XiaomiVacuumActionButton):
    """Start drying the mop pads in the dock."""

    _attr_translation_key = "start_dry"
    _attr_icon = "mdi:fan"

    _action_name = "start_dry"

"""Dust-arrest button entity for xiaomi_vacuum."""

from .action_base import _XiaomiVacuumActionButton


class XiaomiVacuumDustArrestButton(_XiaomiVacuumActionButton):
    """Triggers the dock to empty the vacuum's dust bin."""

    _attr_translation_key = "dust_arrest"
    _attr_icon = "mdi:delete-empty"
    _action_name = "start_dust_arrest"

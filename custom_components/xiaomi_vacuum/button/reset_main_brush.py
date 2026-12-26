"""Main-brush life reset button."""

from homeassistant.const import EntityCategory

from .action_base import _XiaomiVacuumActionButton


class XiaomiVacuumResetMainBrushButton(_XiaomiVacuumActionButton):
    """Reset the main-brush life after replacing it."""

    _attr_translation_key = "reset_main_brush"
    _attr_icon = "mdi:broom"
    _attr_entity_category = EntityCategory.CONFIG
    _action_name = "reset_main_brush"

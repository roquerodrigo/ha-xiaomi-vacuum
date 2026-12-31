"""Button platform for xiaomi_vacuum."""

from typing import TYPE_CHECKING

from ..spec import EntityKey
from .custom_cleaning import XiaomiVacuumCustomCleaningButton
from .custom_cleaning_roster import async_follow_custom_cleanings
from .dust_arrest import XiaomiVacuumDustArrestButton
from .reset_filter import XiaomiVacuumResetFilterButton
from .reset_main_brush import XiaomiVacuumResetMainBrushButton
from .reset_mop import XiaomiVacuumResetMopButton
from .reset_sensor_dirty import XiaomiVacuumResetSensorDirtyButton
from .reset_side_brush import XiaomiVacuumResetSideBrushButton
from .start_dry import XiaomiVacuumStartDryButton
from .start_mop_wash import XiaomiVacuumStartMopWashButton
from .stop_dry import XiaomiVacuumStopDryButton
from .stop_mop_wash import XiaomiVacuumStopMopWashButton

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..entities import XiaomiVacuumEntity
    from ..models import XiaomiVacuumConfigEntry

__all__ = [
    "XiaomiVacuumCustomCleaningButton",
    "XiaomiVacuumDustArrestButton",
    "XiaomiVacuumResetFilterButton",
    "XiaomiVacuumResetMainBrushButton",
    "XiaomiVacuumResetMopButton",
    "XiaomiVacuumResetSensorDirtyButton",
    "XiaomiVacuumResetSideBrushButton",
    "XiaomiVacuumStartDryButton",
    "XiaomiVacuumStartMopWashButton",
    "XiaomiVacuumStopDryButton",
    "XiaomiVacuumStopMopWashButton",
]

_BUTTON_CLASSES: dict[EntityKey, type[XiaomiVacuumEntity]] = {
    EntityKey.DUST_ARREST_BUTTON: XiaomiVacuumDustArrestButton,
    EntityKey.RESET_FILTER_BUTTON: XiaomiVacuumResetFilterButton,
    EntityKey.RESET_MAIN_BRUSH_BUTTON: XiaomiVacuumResetMainBrushButton,
    EntityKey.RESET_MOP_BUTTON: XiaomiVacuumResetMopButton,
    EntityKey.RESET_SENSOR_DIRTY_BUTTON: XiaomiVacuumResetSensorDirtyButton,
    EntityKey.RESET_SIDE_BRUSH_BUTTON: XiaomiVacuumResetSideBrushButton,
    EntityKey.START_DRY_BUTTON: XiaomiVacuumStartDryButton,
    EntityKey.START_MOP_WASH_BUTTON: XiaomiVacuumStartMopWashButton,
    EntityKey.STOP_DRY_BUTTON: XiaomiVacuumStopDryButton,
    EntityKey.STOP_MOP_WASH_BUTTON: XiaomiVacuumStopMopWashButton,
}

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the buttons of the model and those of its custom cleanings."""
    coordinator = entry.runtime_data.coordinator
    entities = [
        cls(coordinator=coordinator)
        for key, cls in _BUTTON_CLASSES.items()
        if key in coordinator.spec.entities
    ]
    async_add_entities(entities)
    async_follow_custom_cleanings(hass, entry, async_add_entities)

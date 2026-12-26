"""Number platform for xiaomi_vacuum."""

from typing import TYPE_CHECKING

from ..spec import EntityKey
from .mop_wash_time_interval import XiaomiVacuumMopWashTimeIntervalNumber
from .volume import XiaomiVacuumVolumeNumber

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..entities import XiaomiVacuumEntity
    from ..models import XiaomiVacuumConfigEntry

__all__ = [
    "XiaomiVacuumMopWashTimeIntervalNumber",
    "XiaomiVacuumVolumeNumber",
]

_NUMBER_CLASSES: dict[EntityKey, type[XiaomiVacuumEntity]] = {
    EntityKey.VOLUME_NUMBER: XiaomiVacuumVolumeNumber,
    EntityKey.MOP_WASH_TIME_INTERVAL_NUMBER: XiaomiVacuumMopWashTimeIntervalNumber,
}

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: XiaomiVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the number entities this model advertises (spec-gated)."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        cls(coordinator)
        for key, cls in _NUMBER_CLASSES.items()
        if key in coordinator.spec.entities
    )

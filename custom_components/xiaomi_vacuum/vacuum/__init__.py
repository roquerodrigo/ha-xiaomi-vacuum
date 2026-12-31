"""Vacuum platform for xiaomi_vacuum."""

from typing import TYPE_CHECKING

from ..spec import EntityKey
from .vacuum import XiaomiVacuum

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import XiaomiVacuumConfigEntry

__all__ = ["XiaomiVacuum"]

PARALLEL_UPDATES = 1

_VACUUM_CLASSES: dict[EntityKey, type[XiaomiVacuum]] = {
    EntityKey.VACUUM: XiaomiVacuum,
}


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: XiaomiVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the vacuum entity this model advertises."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        cls(coordinator)
        for key, cls in _VACUUM_CLASSES.items()
        if key in coordinator.spec.entities
    )

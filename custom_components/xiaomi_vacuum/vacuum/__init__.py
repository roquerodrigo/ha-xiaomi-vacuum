"""Vacuum platform for xiaomi_vacuum."""

from typing import TYPE_CHECKING

from ..api import XiaomiVacuumApiClientError
from ..const import LOGGER
from ..services import async_offer_custom_cleanings
from ..spec import EntityKey, Property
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
    hass: HomeAssistant,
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
    await _async_read_custom_cleanings(hass, entry)


async def _async_read_custom_cleanings(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> None:
    """Read the vacuum's custom cleanings when it is reachable and offer them."""
    data = entry.runtime_data
    if Property.USER_DEFINE_SWEEP_CONFIG not in data.coordinator.spec.property_mapping:
        return
    if not data.coordinator.last_update_success:
        return
    try:
        cleanings = await data.client.async_get_custom_cleanings()
    except XiaomiVacuumApiClientError as exception:
        LOGGER.warning("Failed to read custom cleanings: %s", exception)
        return
    async_offer_custom_cleanings(hass, entry, cleanings)

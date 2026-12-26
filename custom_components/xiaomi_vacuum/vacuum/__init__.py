"""Vacuum platform for xiaomi_vacuum."""

from typing import TYPE_CHECKING

from homeassistant.core import callback

from ..api import XiaomiVacuumApiClientError
from ..const import DOMAIN, LOGGER
from ..services import async_offer_custom_cleanings
from ..spec import EntityKey, Property
from .vacuum import XiaomiVacuum

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import VacuumState, XiaomiVacuumConfigEntry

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
    if Property.USER_DEFINE_SWEEP_CONFIG in coordinator.spec.property_mapping:
        _async_read_custom_cleanings_once(hass, entry)


@callback
def _async_read_custom_cleanings_once(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> None:
    """Offer the saved cleanings as soon as the vacuum answers, now or later."""
    coordinator = entry.runtime_data.coordinator
    is_read = False

    @callback
    def read_once() -> None:
        nonlocal is_read
        state: VacuumState | None = coordinator.data
        if is_read or state is None or not coordinator.last_update_success:
            return
        is_read = True
        entry.async_create_background_task(
            hass, _async_read_custom_cleanings(hass, entry), f"{DOMAIN}_cleanings"
        )

    entry.async_on_unload(coordinator.async_add_listener(read_once))
    read_once()


async def _async_read_custom_cleanings(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> None:
    try:
        cleanings = await entry.runtime_data.client.async_get_custom_cleanings()
    except XiaomiVacuumApiClientError as exception:
        LOGGER.warning("Failed to read custom cleanings: %s", exception)
        return
    async_offer_custom_cleanings(hass, entry, cleanings)

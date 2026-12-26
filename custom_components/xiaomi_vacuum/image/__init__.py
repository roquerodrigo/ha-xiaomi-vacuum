"""Image platform serving the rendered vacuum map (cloud-backed)."""

from typing import TYPE_CHECKING

from ..spec import EntityKey
from .map_image import XiaomiVacuumMapImage

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import XiaomiVacuumConfigEntry

__all__ = ["XiaomiVacuumMapImage"]

PARALLEL_UPDATES = 0

_IMAGE_CLASSES: dict[EntityKey, type[XiaomiVacuumMapImage]] = {
    EntityKey.MAP_IMAGE: XiaomiVacuumMapImage,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the map image, of a model with a map in a Xiaomi account."""
    map_coordinator = entry.runtime_data.map_coordinator
    if map_coordinator is None:
        return
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        cls(hass, coordinator, map_coordinator)
        for key, cls in _IMAGE_CLASSES.items()
        if key in coordinator.spec.entities
    )

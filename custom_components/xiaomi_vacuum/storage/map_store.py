"""Store of the last map, served after a restart until there is another."""

import base64
from typing import TYPE_CHECKING

from homeassistant.helpers.storage import Store

from ..const import DOMAIN, LOGGER
from ..models import VacuumMap

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .stored_map import StoredMap

STORAGE_VERSION = 1


class XiaomiVacuumMapStore:
    """Keeps the last map of an entry on the disk."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize the store without reading it."""
        self._store: Store[StoredMap] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.map_{entry_id}"
        )

    async def async_load(self) -> VacuumMap | None:
        """Return the stored map, or ``None`` when there is none that can be used."""
        stored = await self._store.async_load()
        if not stored:
            return None
        try:
            png = base64.b64decode(stored["png_b64"], validate=True)
        except (KeyError, ValueError) as exception:
            LOGGER.warning("Discarding corrupt cached map: %s", exception)
            return None
        return VacuumMap(
            png=png,
            calibration=stored.get("calibration"),
            rooms=tuple(stored.get("rooms", ())),
        )

    async def async_save(self, vacuum_map: VacuumMap) -> None:
        """Write a map."""
        await self._store.async_save(_serialize(vacuum_map))


def _serialize(vacuum_map: VacuumMap) -> StoredMap:
    stored: StoredMap = {"png_b64": base64.b64encode(vacuum_map.png).decode()}
    if vacuum_map.calibration is not None:
        stored["calibration"] = vacuum_map.calibration
    if vacuum_map.rooms:
        stored["rooms"] = list(vacuum_map.rooms)
    return stored

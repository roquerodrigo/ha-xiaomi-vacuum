"""Store of the last map, served after a restart until there is another."""

import base64
from typing import TYPE_CHECKING, cast

from homeassistant.core import callback
from homeassistant.helpers.storage import Store

from ..const import DOMAIN, LOGGER
from ..models import VacuumMap

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .stored_map import StoredMap

STORAGE_VERSION = 1
_SAVE_DELAY_SECONDS = 300


class XiaomiVacuumMapStore:
    """Keeps the last map of an entry on the disk."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize the store without reading it."""
        self._store: Store[StoredMap] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.map_{entry_id}"
        )
        self._waiting: VacuumMap | None = None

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

    @callback
    def async_schedule_save(self, vacuum_map: VacuumMap) -> None:
        """
        Write a map once there was no other for a while.

        A cleaning brings a new one every few seconds, and only the last matters.
        Home Assistant writes what is waiting when it stops.
        """
        self._waiting = vacuum_map
        self._store.async_delay_save(self._serialize_waiting, _SAVE_DELAY_SECONDS)

    async def async_flush(self) -> None:
        """Write the map that is waiting, if there is one."""
        if self._waiting is not None:
            await self._store.async_save(self._serialize_waiting())

    async def async_remove(self) -> None:
        """Delete the file."""
        await self._store.async_remove()

    def _serialize_waiting(self) -> StoredMap:
        vacuum_map = cast("VacuumMap", self._waiting)
        self._waiting = None
        return _serialize(vacuum_map)


def _serialize(vacuum_map: VacuumMap) -> StoredMap:
    stored: StoredMap = {"png_b64": base64.b64encode(vacuum_map.png).decode()}
    if vacuum_map.calibration is not None:
        stored["calibration"] = vacuum_map.calibration
    if vacuum_map.rooms:
        stored["rooms"] = list(vacuum_map.rooms)
    return stored

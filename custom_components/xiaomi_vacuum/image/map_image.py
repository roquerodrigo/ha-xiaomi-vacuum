"""Map image entity for xiaomi_vacuum (cloud-backed)."""

from typing import TYPE_CHECKING

from homeassistant.components.image import ImageEntity
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from ..entities import XiaomiVacuumEntity
from .calibration_points import build_calibration_points

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import HomeAssistant

    from ..coordinators import XiaomiVacuumMapCoordinator, XiaomiVacuumStateCoordinator
    from ..models import VacuumMap
    from .map_attributes import MapAttributes


class XiaomiVacuumMapImage(XiaomiVacuumEntity, ImageEntity):
    """The last map of the vacuum."""

    _attr_translation_key = "map"
    _attr_content_type = "image/png"
    # Geometry of the served PNG and a long path, not history worth recording.
    _unrecorded_attributes = frozenset({"calibration", "calibration_points", "path"})

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: XiaomiVacuumStateCoordinator,
        map_coordinator: XiaomiVacuumMapCoordinator,
    ) -> None:
        """Start with the stored map, if there is one."""
        XiaomiVacuumEntity.__init__(self, coordinator)
        ImageEntity.__init__(self, hass)
        self._map_coordinator = map_coordinator
        self._map: VacuumMap | None = map_coordinator.data
        self._updated_at = dt_util.utcnow()

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_map"

    @property
    def available(self) -> bool:
        """
        Available whenever a map image exists, even if the robot is offline.

        Decoupled from the state coordinator on purpose: an unavailable image
        entity makes the frontend request the map with ``token=undefined``,
        which Home Assistant logs as an invalid-authentication attempt.
        """
        return self._map is not None

    @property
    def image_last_updated(self) -> datetime:
        """Return when the map changed."""
        return self._updated_at

    @property
    def extra_state_attributes(self) -> MapAttributes:
        """Expose the served PNG's calibration and where the vacuum is on it."""
        calibration = self._map.calibration if self._map is not None else None
        location = self._map.location if self._map is not None else None
        return {
            "calibration_points": (
                build_calibration_points(calibration)
                if calibration is not None
                else None
            ),
            "calibration": calibration,
            "vacuum_position": location.vacuum_position if location else None,
            "vacuum_room": location.vacuum_room if location else None,
            "charger_position": location.charger_position if location else None,
            "cleaned_path": location.cleaned_path if location else None,
            "path": location.path if location else None,
        }

    async def async_added_to_hass(self) -> None:
        """Follow the maps too, besides the state of the vacuum."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._map_coordinator.async_add_listener(self._handle_map_update)
        )
        # One may have arrived since the entity was created.
        self._handle_map_update()

    async def async_image(self) -> bytes | None:
        """Serve the map the state describes."""
        return self._map.png if self._map is not None else None

    @callback
    def _handle_map_update(self) -> None:
        vacuum_map = self._map_coordinator.data
        # The calibration counts as well: a map stored before it existed comes
        # without it, and the first poll may draw the very same PNG.
        if vacuum_map is None or (
            self._map is not None
            and vacuum_map.png == self._map.png
            and vacuum_map.calibration == self._map.calibration
            and vacuum_map.location == self._map.location
        ):
            return
        self._map = vacuum_map
        self._updated_at = dt_util.utcnow()
        self.async_write_ha_state()

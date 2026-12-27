"""Coordinator that downloads and renders the map of the Xiaomi account."""

from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)
from xiaomi_vacuum_sdk import MapRenderer, RenderOptions

from ..cloud import XiaomiCloudAuthError, XiaomiCloudConnectionError
from ..const import DOMAIN, LOGGER
from ..issues import async_delete_vacuum_not_in_account_issue
from ..models import MapCalibration, MapRoom, VacuumMap
from ..spec import CleaningJobSignal
from .map_location import locate

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..cloud import XiaomiCloud
    from ..models import VacuumState, XiaomiCloudDevice, XiaomiVacuumConfigEntry
    from ..storage import XiaomiVacuumMapStore
    from .state_coordinator import XiaomiVacuumStateCoordinator

MAP_UPDATE_INTERVAL = timedelta(seconds=60)
# While a job runs, vacuums re-upload the map with the path driven so far every
# few tens of seconds; polling this often lets the image follow the robot.
# Keep it clear of 15 s: the Xiaomi cloud closes idle connections at about that
# age, and a poll that reuses one as it closes fails with a connection reset.
MAP_CLEANING_UPDATE_INTERVAL = timedelta(seconds=20)


class XiaomiVacuumMapCoordinator(DataUpdateCoordinator["VacuumMap | None"]):
    """
    Poll the cloud for the latest map and render it to a PNG.

    The data is ``None`` until there is a map, stored or downloaded. A poll that
    brings nothing new keeps the last one.
    """

    config_entry: XiaomiVacuumConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: XiaomiVacuumConfigEntry,
        *,
        cloud: XiaomiCloud,
        state_coordinator: XiaomiVacuumStateCoordinator,
        store: XiaomiVacuumMapStore,
    ) -> None:
        """Initialize the coordinator at the pace of a parked vacuum."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN}_map",
            update_interval=MAP_UPDATE_INTERVAL,
            always_update=False,
        )
        self._cloud = cloud
        self._state_coordinator = state_coordinator
        self._store = store
        self._last_raw: bytes | None = None
        self._renderer = MapRenderer(RenderOptions())
        self._is_cleaning = False
        #: The account gave the map the last time it was asked for it.
        self.is_map_served = False

    @callback
    def async_follow_cleaning_job(self) -> None:
        """
        Poll faster while a cleaning job runs; fetch the map when one starts or ends.

        Statuses that do not tell whether a job is underway keep the current
        cadence, as the cleaning binary sensor keeps its verdict. There is no
        state while the robot has been offline since startup.
        """
        state: VacuumState | None = self._state_coordinator.data
        if state is None:
            return
        signal = self._state_coordinator.spec.cleaning_job_signal(
            state.status, state.task_status
        )
        if signal is CleaningJobSignal.INCONCLUSIVE:
            return
        is_cleaning = signal is CleaningJobSignal.IN_PROGRESS
        if is_cleaning == self._is_cleaning:
            return
        self._is_cleaning = is_cleaning
        self.update_interval = (
            MAP_CLEANING_UPDATE_INTERVAL if is_cleaning else MAP_UPDATE_INTERVAL
        )
        self.config_entry.async_create_background_task(
            self.hass, self.async_request_refresh(), f"{DOMAIN}_map_job_refresh"
        )

    async def async_load_stored(self) -> None:
        """Serve the last map of the previous run until there is another."""
        if (stored := await self._store.async_load()) is not None:
            self.async_set_updated_data(stored)

    async def _async_update_data(self) -> VacuumMap | None:
        """Download the map and render it when it changed."""
        state: VacuumState | None = self._state_coordinator.data
        device = self._cloud.device
        if state is None or not state.map_obj_name or device is None:
            LOGGER.debug("No map name or cloud device; skipping map update")
            return self.data
        try:
            raw = await self._cloud.async_get_map_bytes(state.map_obj_name)
            LOGGER.debug("Map of %s bytes", len(raw) if raw else 0)
            self.is_map_served = bool(raw)
            if raw:
                async_delete_vacuum_not_in_account_issue(self.hass, self.config_entry)
            if not raw or raw == self._last_raw:
                return self.data
            rendered = await self.hass.async_add_executor_job(self._render, raw, device)
        except XiaomiCloudAuthError as exception:
            # The stored session expired: prompt reauth (HA dedupes concurrent
            # flows) and keep serving the last rendered map meanwhile.
            LOGGER.warning("Cloud session rejected; starting reauth: %s", exception)
            self.config_entry.async_start_reauth(self.hass)
            return self.data
        except Exception as exception:
            is_unreachable = isinstance(exception, XiaomiCloudConnectionError)
            failure = UpdateFailedUnreachable if is_unreachable else UpdateFailed
            raise failure(
                translation_domain=DOMAIN,
                translation_key="map_update_failed",
                translation_placeholders={"error": str(exception)},
            ) from exception
        if rendered is None:
            LOGGER.debug("The map cannot be drawn yet")
            return self.data
        # Only after it was drawn, so a map that failed is tried again.
        self._last_raw = raw
        if rendered != self.data:
            self._store.async_schedule_save(rendered)
        return rendered

    def _render(self, raw: bytes, device: XiaomiCloudDevice) -> VacuumMap | None:
        """
        Decrypt, parse and draw the map, which takes the executor.

        The renderer returns the projection it drew with, so the calibration
        describes the served PNG exactly.
        """
        map_format = self._state_coordinator.spec.map_format
        rendered = map_format.render(
            self._renderer, raw, model=device.model, device_id=device.device_id
        )
        if rendered is None:
            return None
        coordinates = rendered.coordinates
        calibration: MapCalibration = {
            "origin_x": coordinates.origin_x,
            "origin_y": coordinates.origin_y,
            "resolution": coordinates.resolution,
            "width": rendered.map_data.width,
            "height": coordinates.grid_height,
            "scale": coordinates.scale,
            # RenderOptions.border is an int; CoordinateSystem widens it.
            "border": int(coordinates.offset),
        }
        rooms = tuple(
            MapRoom(id=str(segment.id), name=segment.name)
            for segment in rendered.map_data.segments
        )
        return VacuumMap(
            png=rendered.png,
            calibration=calibration,
            rooms=rooms,
            location=locate(rendered.map_data, map_format.room_cell_offset),
        )

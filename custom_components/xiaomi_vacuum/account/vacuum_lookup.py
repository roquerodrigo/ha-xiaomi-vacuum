"""Lookup of the vacuum of an entry in its Xiaomi account."""

from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later

from ..cloud import (
    XiaomiCloudAuthError,
    XiaomiCloudConnectionError,
    XiaomiCloudDeviceNotFoundError,
    XiaomiCloudDeviceTokenError,
)
from ..const import CONF_TOKEN, DOMAIN, LOGGER
from ..issues import (
    async_create_vacuum_not_in_account_issue,
    async_create_vacuum_paired_again_issue,
    async_delete_vacuum_not_in_account_issue,
    async_delete_vacuum_paired_again_issue,
)
from .cloud_device import async_store_cloud_device

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import CALLBACK_TYPE, HomeAssistant

    from ..cloud import XiaomiCloud
    from ..coordinators import XiaomiVacuumMapCoordinator
    from ..models import XiaomiVacuumConfigEntry

# Seconds between two lookups, doubled each time.
_SHORTEST_PAUSE = 60
_LONGEST_PAUSE = 3600


class VacuumLookup:
    """
    Checks in the background that the account has the vacuum, telling when it has not.

    It goes on until the vacuum is found. Only a cloud that does not answer about a
    vacuum that an earlier setup found is not asked again: nothing depends on it.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: XiaomiVacuumConfigEntry,
        cloud: XiaomiCloud,
        map_coordinator: XiaomiVacuumMapCoordinator,
    ) -> None:
        """Prepare the lookup of the vacuum of an entry."""
        self._hass = hass
        self._entry = entry
        self._cloud = cloud
        self._map_coordinator = map_coordinator
        self._cancel_next: CALLBACK_TYPE | None = None
        self._pause = _SHORTEST_PAUSE
        self._misses = 0

    @callback
    def async_start(self) -> None:
        """Look for the vacuum until the entry is unloaded."""
        self._entry.async_on_unload(self._async_stop)
        self._async_look_up_now()

    @callback
    def _async_stop(self) -> None:
        if self._cancel_next is not None:
            self._cancel_next()
            self._cancel_next = None

    @callback
    def _async_look_up_now(self, _now: datetime | None = None) -> None:
        self._cancel_next = None
        self._entry.async_create_background_task(
            self._hass, self._async_look_up(), f"{DOMAIN}_find_cloud_device"
        )

    async def _async_look_up(self) -> None:
        was_known = self._cloud.device is not None
        try:
            device = await self._cloud.async_resolve_device(
                self._entry.data[CONF_TOKEN], self._entry.unique_id
            )
        except XiaomiCloudAuthError as exception:
            LOGGER.warning(
                "The Xiaomi session was lost; starting reauth: %s", exception
            )
            self._entry.async_start_reauth(self._hass)
            return
        except XiaomiCloudDeviceTokenError as exception:
            LOGGER.warning("The entry must be reconfigured: %s", exception)
            async_delete_vacuum_not_in_account_issue(self._hass, self._entry)
            async_create_vacuum_paired_again_issue(self._hass, self._entry)
            return
        except XiaomiCloudDeviceNotFoundError as exception:
            LOGGER.debug("%s", exception)
            self._misses += 1
            # A single list without the vacuum may be a bad answer, and a map that
            # arrives says that the account has it.
            if self._misses > 1 and not self._map_coordinator.is_map_served:
                async_create_vacuum_not_in_account_issue(self._hass, self._entry)
        except XiaomiCloudConnectionError as exception:
            LOGGER.debug("The vacuum was not checked in the account: %s", exception)
            if was_known and not self._misses:
                return
        else:
            async_delete_vacuum_not_in_account_issue(self._hass, self._entry)
            async_delete_vacuum_paired_again_issue(self._hass, self._entry)
            async_store_cloud_device(self._hass, self._entry, device)
            if not was_known:
                await self._map_coordinator.async_request_refresh()
            return
        self._cancel_next = async_call_later(
            self._hass, self._pause, self._async_look_up_now
        )
        self._pause = min(self._pause * 2, _LONGEST_PAUSE)

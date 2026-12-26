"""The connection of an entry to its Xiaomi account."""

from functools import partial
from typing import TYPE_CHECKING, cast

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later

from ..cloud import XiaomiCloud, XiaomiCloudConnectionError
from ..const import DOMAIN, LOGGER
from .cloud_device import async_find_cloud_device, stored_cloud_device
from .cloud_session import async_store_cloud_session, stored_cloud_session

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from homeassistant.core import HomeAssistant

    from ..models import XiaomiVacuumConfigData, XiaomiVacuumConfigEntry

# Seconds between two lookups of a vacuum that was never found in the account.
_SHORTEST_PAUSE = 60
_LONGEST_PAUSE = 3600


@callback
def async_create_cloud(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> XiaomiCloud | None:
    """
    Resume the session of an entry, or return ``None`` when it has no account.

    Nothing is requested. The vacuum found by a previous setup is used from the
    start; without one, the client knows no vacuum and asks nothing about it.
    """
    config = cast("XiaomiVacuumConfigData", entry.data)
    country = config.get("cloud_country")
    tokens = stored_cloud_session(config)
    if not country or tokens is None:
        return None
    cloud = XiaomiCloud(
        hass, country, tokens, partial(async_store_cloud_session, hass, entry)
    )
    if (device := stored_cloud_device(config)) is not None:
        cloud.adopt_device(device)
    return cloud


@callback
def async_connect_account(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
    cloud: XiaomiCloud,
    on_found: Callable[[], Awaitable[None]],
) -> None:
    """
    Check the vacuum and the session of the account, in the background.

    A vacuum that was never found is looked up until the cloud answers, and then
    ``on_found`` is called: nothing about it could be asked before.
    """

    @callback
    def look_up(failures: int, _now: datetime | None = None) -> None:
        entry.async_create_background_task(
            hass, async_look_up(failures), f"{DOMAIN}_find_cloud_device"
        )

    async def async_look_up(failures: int) -> None:
        is_known = cloud.device is not None
        try:
            await async_find_cloud_device(hass, entry, cloud)
        except XiaomiCloudConnectionError as exception:
            LOGGER.debug("The vacuum was not checked in the account: %s", exception)
            if not is_known:
                pause = min(_SHORTEST_PAUSE * 2**failures, _LONGEST_PAUSE)
                entry.async_on_unload(
                    async_call_later(hass, pause, partial(look_up, failures + 1))
                )
            return
        if not is_known and cloud.device is not None:
            await on_found()

    look_up(0)

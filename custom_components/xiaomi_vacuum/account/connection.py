"""The connection of an entry to its Xiaomi account."""

from functools import partial
from typing import TYPE_CHECKING, cast

from homeassistant.core import callback

from ..cloud import XiaomiCloud
from .cloud_device import stored_cloud_device
from .cloud_session import async_store_cloud_session, stored_cloud_session

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import XiaomiVacuumConfigData, XiaomiVacuumConfigEntry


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

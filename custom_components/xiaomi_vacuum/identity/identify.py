"""Ask a vacuum that was never set up what it is."""

from typing import TYPE_CHECKING

from homeassistant.exceptions import ConfigEntryNotReady

from ..api import XiaomiVacuumApiClient, XiaomiVacuumApiClientError
from ..const import CONF_HOST, CONF_TOKEN, DOMAIN
from ..spec import DEFAULT_MODEL, get_spec
from .device_info import async_store_device_info

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import XiaomiVacuumConfigEntry, XiaomiVacuumDeviceInfo


async def async_identify(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> XiaomiVacuumDeviceInfo:
    """Ask the vacuum what it is, which tells the entities to create."""
    client = XiaomiVacuumApiClient(
        entry.data[CONF_HOST], entry.data[CONF_TOKEN], get_spec(DEFAULT_MODEL)
    )
    try:
        device_info = await client.async_get_info()
    except XiaomiVacuumApiClientError as exception:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="update_failed",
            translation_placeholders={"error": str(exception)},
        ) from exception
    finally:
        await client.async_close()

    async_store_device_info(hass, entry, device_info)

    return device_info

"""The vacuum in the account, stored so that a start does not wait for the cloud."""

from typing import TYPE_CHECKING, cast

from homeassistant.core import callback

from ..cloud import XiaomiCloudAuthError, XiaomiCloudDeviceNotFoundError
from ..const import CONF_CLOUD_DEVICE, CONF_TOKEN, LOGGER
from ..issues import (
    async_create_vacuum_not_in_account_issue,
    async_delete_vacuum_not_in_account_issue,
)
from ..models import StoredCloudDevice, XiaomiCloudDevice

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..cloud import XiaomiCloud
    from ..models import XiaomiVacuumConfigData, XiaomiVacuumConfigEntry


def stored_cloud_device(config: XiaomiVacuumConfigData) -> XiaomiCloudDevice | None:
    """
    Return the vacuum found by a previous setup, or ``None`` to look it up again.

    Finding the vacuum in the account walks every home through the cloud API, yet
    its id, model and region never change for an entry. What was stored for another
    region (the entry was reconfigured since) or without a field is not used.
    """
    stored = config.get("cloud_device")
    if not isinstance(stored, dict):
        return None
    if not (stored.get("device_id") and stored.get("model")):
        return None
    name = stored.get("name")
    country = config.get("cloud_country")
    if name is None or country is None or stored.get("country") != country:
        return None
    return XiaomiCloudDevice(
        device_id=stored["device_id"],
        name=name,
        model=stored["model"],
        token=config["token"],
        country=country,
        local_ip=stored.get("local_ip"),
        mac=stored.get("mac"),
    )


async def async_find_cloud_device(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry, cloud: XiaomiCloud
) -> None:
    """
    Look the vacuum up in the account and store it, telling what somebody must fix.

    An account that does not list it is an issue: another sign-in would not change
    that. A cloud that cannot be reached raises ``XiaomiCloudConnectionError``.
    """
    try:
        device = await cloud.async_resolve_device(entry.data[CONF_TOKEN])
    except XiaomiCloudAuthError as exception:
        LOGGER.warning("The Xiaomi session was lost; starting reauth: %s", exception)
        entry.async_start_reauth(hass)
        return
    except XiaomiCloudDeviceNotFoundError as exception:
        LOGGER.warning("There will be no map: %s", exception)
        async_create_vacuum_not_in_account_issue(hass, entry)
        return
    async_delete_vacuum_not_in_account_issue(hass, entry)
    async_store_cloud_device(hass, entry, device)


@callback
def async_store_cloud_device(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry, device: XiaomiCloudDevice
) -> None:
    """Store the vacuum of the account, without its token: the entry has it."""
    config = cast("XiaomiVacuumConfigData", entry.data)
    stored = StoredCloudDevice(
        device_id=device.device_id,
        name=device.name,
        model=device.model,
        country=device.country,
        local_ip=device.local_ip,
        mac=device.mac,
    )
    if config.get("cloud_device") != stored:
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_CLOUD_DEVICE: stored}
        )

"""The last identity the vacuum reported."""

from typing import TYPE_CHECKING, cast

from homeassistant.core import callback

from ..const import CONF_DEVICE_INFO
from ..models import StoredDeviceInfo, XiaomiVacuumDeviceInfo
from ..spec import DEFAULT_MODEL

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import XiaomiVacuumConfigData, XiaomiVacuumConfigEntry


def stored_device_info(
    config: XiaomiVacuumConfigData,
) -> XiaomiVacuumDeviceInfo | None:
    """Return the identity of a previous setup, or ``None`` before the first one."""
    stored = config.get("device_info")
    if not isinstance(stored, dict) or not stored:
        return None
    return XiaomiVacuumDeviceInfo(
        model=stored.get("model") or DEFAULT_MODEL,
        mac_address=stored.get("mac_address"),
        firmware_version=stored.get("firmware_version"),
        hardware_version=stored.get("hardware_version"),
    )


@callback
def async_store_device_info(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
    device_info: XiaomiVacuumDeviceInfo,
) -> None:
    """Store the identity, so entities exist even with the vacuum powered off."""
    config = cast("XiaomiVacuumConfigData", entry.data)
    stored = StoredDeviceInfo(
        model=device_info.model,
        mac_address=device_info.mac_address,
        firmware_version=device_info.firmware_version,
        hardware_version=device_info.hardware_version,
    )
    if config.get("device_info") != stored:
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_DEVICE_INFO: stored}
        )

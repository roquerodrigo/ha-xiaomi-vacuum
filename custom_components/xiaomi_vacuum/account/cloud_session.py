"""The session of the account, stored so that nobody signs in at each start."""

from typing import TYPE_CHECKING

from homeassistant.core import callback

from ..const import (
    CONF_CLOUD_DEVICE_ID,
    CONF_CLOUD_PASS_TOKEN,
    CONF_CLOUD_SERVICE_TOKEN,
    CONF_CLOUD_SSECURITY,
    CONF_CLOUD_USER_ID,
)
from ..models import CloudSessionTokens

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import XiaomiVacuumConfigData, XiaomiVacuumConfigEntry


def stored_cloud_session(config: XiaomiVacuumConfigData) -> CloudSessionTokens | None:
    """Return the session an entry has stored, or ``None`` when it has none."""
    ssecurity = config.get("cloud_ssecurity")
    service_token = config.get("cloud_service_token")
    user_id = config.get("cloud_user_id")
    if not (ssecurity and service_token and user_id):
        return None
    return CloudSessionTokens(
        ssecurity=ssecurity,
        service_token=service_token,
        user_id=user_id,
        pass_token=config.get("cloud_pass_token"),
        device_id=config.get("cloud_device_id"),
    )


def cloud_session_data(tokens: CloudSessionTokens) -> dict[str, str | None]:
    """Return the keys of the entry that hold a session."""
    data: dict[str, str | None] = {
        CONF_CLOUD_SSECURITY: tokens.ssecurity,
        CONF_CLOUD_SERVICE_TOKEN: tokens.service_token,
        CONF_CLOUD_USER_ID: tokens.user_id,
    }
    # Only a QR login yields these; never wipe stored ones with a blank.
    if tokens.pass_token:
        data[CONF_CLOUD_PASS_TOKEN] = tokens.pass_token
        data[CONF_CLOUD_DEVICE_ID] = tokens.device_id
    return data


@callback
def async_store_cloud_session(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry, tokens: CloudSessionTokens
) -> None:
    """Store a renewed session, whose old tokens no longer work."""
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, **cloud_session_data(tokens)}
    )

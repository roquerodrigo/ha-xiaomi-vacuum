"""Diagnostics support for xiaomi_vacuum."""

from dataclasses import asdict
from typing import TYPE_CHECKING, cast

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntryState

from .account import stored_cloud_session
from .const import (
    CONF_CLOUD_DEVICE_ID,
    CONF_CLOUD_PASS_TOKEN,
    CONF_CLOUD_SERVICE_TOKEN,
    CONF_CLOUD_SSECURITY,
    CONF_CLOUD_USER_ID,
    CONF_HOST,
    CONF_NAME,
    CONF_TOKEN,
)
from .identity import stored_device_info
from .rooms import redact_room_names
from .spec import SUPPORTED_MODELS

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .models import (
        JsonObject,
        VacuumState,
        XiaomiVacuumConfigData,
        XiaomiVacuumConfigEntry,
        XiaomiVacuumDiagnosticsPayload,
    )

TO_REDACT: frozenset[str] = frozenset(
    {
        CONF_CLOUD_DEVICE_ID,
        CONF_CLOUD_PASS_TOKEN,
        CONF_CLOUD_SERVICE_TOKEN,
        CONF_CLOUD_SSECURITY,
        CONF_CLOUD_USER_ID,
        CONF_HOST,
        CONF_NAME,
        CONF_TOKEN,
        # Inside what the entry stores of the vacuum and of the account.
        "device_id",
        "local_ip",
        "mac",
        "mac_address",
        # Its path has the account and the vacuum.
        "map_obj_name",
    }
)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: XiaomiVacuumConfigEntry,
) -> XiaomiVacuumDiagnosticsPayload:
    """
    Return diagnostics without the entry title, which is the name of the vacuum.

    They are also asked for when the setup failed, and the runtime data only
    exists on a loaded entry.
    """
    config = cast("XiaomiVacuumConfigData", entry.data)
    device_info = stored_device_info(config)
    state: VacuumState | None = None
    is_answering = False
    if entry.state is ConfigEntryState.LOADED:
        coordinator = entry.runtime_data.coordinator
        device_info = coordinator.device_info
        state = coordinator.data
        is_answering = coordinator.last_update_success
    model = device_info.model if device_info else None
    return {
        "entry": {
            "version": entry.version,
            "domain": entry.domain,
            "state": entry.state.value,
            "data": async_redact_data(entry.data, TO_REDACT),
        },
        "device": {
            "model": model,
            "supported": model in SUPPORTED_MODELS,
            "firmware_version": device_info.firmware_version if device_info else None,
            "hardware_version": device_info.hardware_version if device_info else None,
        },
        "coordinator_state": _redact_state(state) if state is not None else None,
        "coordinator_last_update_success": is_answering,
        "has_cloud_session": stored_cloud_session(config) is not None,
    }


def _redact_state(state: VacuumState) -> JsonObject:
    """Return the last state, keeping the shape of the rooms and not their names."""
    values: JsonObject = {
        **asdict(state),
        "room_information": redact_room_names(state.room_information),
    }
    return cast("JsonObject", async_redact_data(values, TO_REDACT))

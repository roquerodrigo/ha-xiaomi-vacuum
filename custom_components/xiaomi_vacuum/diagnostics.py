"""Diagnostics support for xiaomi_vacuum."""

from dataclasses import asdict
from typing import TYPE_CHECKING, cast

from homeassistant.components.diagnostics import async_redact_data

from .const import (
    CONF_CLOUD_DEVICE_ID,
    CONF_CLOUD_PASS_TOKEN,
    CONF_CLOUD_SERVICE_TOKEN,
    CONF_CLOUD_SSECURITY,
    CONF_CLOUD_USER_ID,
    CONF_TOKEN,
)
from .spec import SUPPORTED_MODELS

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .models import (
        JsonObject,
        XiaomiVacuumConfigEntry,
        XiaomiVacuumDiagnosticsDevice,
        XiaomiVacuumDiagnosticsEntry,
        XiaomiVacuumDiagnosticsPayload,
    )

TO_REDACT: frozenset[str] = frozenset(
    {
        CONF_TOKEN,
        CONF_CLOUD_SSECURITY,
        CONF_CLOUD_SERVICE_TOKEN,
        CONF_CLOUD_USER_ID,
        CONF_CLOUD_PASS_TOKEN,
        CONF_CLOUD_DEVICE_ID,
    },
)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 - signature fixed by Home Assistant
    entry: XiaomiVacuumConfigEntry,
) -> XiaomiVacuumDiagnosticsPayload:
    """Return diagnostics for a config entry, with cloud credentials redacted."""
    runtime = entry.runtime_data
    redacted_data = cast(
        "JsonObject",
        async_redact_data(dict(entry.data), set(TO_REDACT)),
    )
    diagnostics_entry: XiaomiVacuumDiagnosticsEntry = {
        "title": entry.title,
        "version": entry.version,
        "domain": entry.domain,
        "data": redacted_data,
    }
    coordinator = runtime.coordinator
    model = coordinator.device_info.model
    device: XiaomiVacuumDiagnosticsDevice = {
        "model": model,
        "supported": model in SUPPORTED_MODELS,
        "firmware_version": coordinator.device_info.firmware_version,
        "hardware_version": coordinator.device_info.hardware_version,
    }
    # `coordinator.data` is typed non-optional but is still None at runtime
    # when the tolerated offline first refresh failed.
    coordinator_state = (
        cast("JsonObject", asdict(coordinator.data)) if coordinator.data else {}
    )
    return {
        "entry": diagnostics_entry,
        "device": device,
        "coordinator_state": coordinator_state,
        "coordinator_last_update_success": coordinator.last_update_success,
        "has_cloud_session": runtime.map_coordinator is not None,
    }

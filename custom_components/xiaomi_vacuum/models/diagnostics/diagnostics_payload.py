"""Payload of the diagnostics dump."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from ..json_types import JsonObject
    from .diagnostics_device import XiaomiVacuumDiagnosticsDevice
    from .diagnostics_entry import XiaomiVacuumDiagnosticsEntry


class XiaomiVacuumDiagnosticsPayload(TypedDict):
    """Full diagnostics payload for one config entry."""

    entry: XiaomiVacuumDiagnosticsEntry
    device: XiaomiVacuumDiagnosticsDevice
    coordinator_state: JsonObject | None
    coordinator_last_update_success: bool
    has_cloud_session: bool

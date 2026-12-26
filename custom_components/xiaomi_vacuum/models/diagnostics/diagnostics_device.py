"""Device section of the diagnostics dump."""

from typing import TypedDict


class XiaomiVacuumDiagnosticsDevice(TypedDict):
    """Summary of the vacuum of the entry."""

    model: str | None
    supported: bool
    firmware_version: str | None
    hardware_version: str | None

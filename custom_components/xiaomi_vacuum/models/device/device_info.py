"""The identity a vacuum reports."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class XiaomiVacuumDeviceInfo:
    """What the vacuum says about itself in the handshake."""

    model: str
    mac_address: str | None
    firmware_version: str | None
    hardware_version: str | None

"""The identity of the vacuum as the config entry stores it."""

from typing import TypedDict


class StoredDeviceInfo(TypedDict):
    """The last identity the vacuum reported, under ``device_info``."""

    model: str | None
    mac_address: str | None
    firmware_version: str | None
    hardware_version: str | None

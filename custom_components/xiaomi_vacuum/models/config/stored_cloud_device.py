"""The vacuum of the Xiaomi account as the config entry stores it."""

from typing import TypedDict


class StoredCloudDevice(TypedDict):
    """The vacuum found in the account, under ``cloud_device``, without its token."""

    device_id: str
    name: str
    model: str
    country: str
    local_ip: str | None
    mac: str | None

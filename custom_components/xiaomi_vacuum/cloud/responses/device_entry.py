"""A device of a home."""

from typing import NotRequired, TypedDict


class DeviceEntry(TypedDict):
    """A single device from the ``home_device_list`` answer."""

    did: str
    name: str
    model: str
    token: str
    localip: NotRequired[str | None]
    local_ip: NotRequired[str | None]
    mac: NotRequired[str | None]

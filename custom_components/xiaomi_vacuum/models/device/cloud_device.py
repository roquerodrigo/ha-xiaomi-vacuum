"""A vacuum as the Xiaomi account lists it."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class XiaomiCloudDevice:
    """A device of the Xiaomi account."""

    device_id: str
    name: str
    model: str
    token: str = field(repr=False)
    country: str
    local_ip: str | None = None
    mac: str | None = None

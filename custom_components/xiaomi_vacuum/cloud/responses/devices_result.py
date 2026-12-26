"""The devices of a home."""

from typing import TYPE_CHECKING, NotRequired, TypedDict

if TYPE_CHECKING:
    from .device_entry import DeviceEntry


class DevicesResult(TypedDict):
    """``home_device_list`` result."""

    device_info: NotRequired[list[DeviceEntry] | None]

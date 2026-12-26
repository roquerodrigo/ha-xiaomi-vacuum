"""Shapes of the answers of the Xiaomi cloud that the connector reads."""

from .device_entry import DeviceEntry
from .devices_result import DevicesResult
from .home_entry import HomeEntry
from .homes_result import HomesResult
from .map_url_result import MapUrlResult
from .qr_start import QrStart

__all__ = [
    "DeviceEntry",
    "DevicesResult",
    "HomeEntry",
    "HomesResult",
    "MapUrlResult",
    "QrStart",
]

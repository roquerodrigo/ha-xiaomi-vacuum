"""How a model's properties and actions travel to and from the device."""

from __future__ import annotations

from .device_connection import DeviceConnection
from .device_protocol import ActionStep, DeviceProtocol
from .device_protocol_error import DeviceProtocolError
from .miio_protocol import MiioProtocol
from .miot_protocol import MiotProtocol

__all__ = [
    "ActionStep",
    "DeviceConnection",
    "DeviceProtocol",
    "DeviceProtocolError",
    "MiioProtocol",
    "MiotProtocol",
]

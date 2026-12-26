"""Client of the Xiaomi account: sign-in by QR code, map, messages and actions."""

from .client import XiaomiCloud
from .exceptions import (
    XiaomiCloudAuthError,
    XiaomiCloudConnectionError,
    XiaomiCloudError,
)

__all__ = [
    "XiaomiCloud",
    "XiaomiCloudAuthError",
    "XiaomiCloudConnectionError",
    "XiaomiCloudError",
]

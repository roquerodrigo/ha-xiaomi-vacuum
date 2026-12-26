"""Error of a session the Xiaomi cloud refuses."""

from .cloud_error import XiaomiCloudError


class XiaomiCloudAuthError(XiaomiCloudError):
    """The login expired, or the QR code was not scanned: somebody must sign in."""

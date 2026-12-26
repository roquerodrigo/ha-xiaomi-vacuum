"""Error of a Xiaomi cloud that cannot be used right now."""

from .cloud_error import XiaomiCloudError


class XiaomiCloudConnectionError(XiaomiCloudError):
    """The cloud did not answer, or not with what was asked: trying later may work."""

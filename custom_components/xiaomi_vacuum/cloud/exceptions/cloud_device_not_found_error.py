"""Error of an account without the vacuum."""

from .cloud_error import XiaomiCloudError


class XiaomiCloudDeviceNotFoundError(XiaomiCloudError):
    """The account works and does not list the vacuum in the region of the entry."""

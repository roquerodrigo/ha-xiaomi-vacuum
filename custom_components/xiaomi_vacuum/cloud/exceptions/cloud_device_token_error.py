"""Error of a vacuum whose local token changed."""

from .cloud_error import XiaomiCloudError


class XiaomiCloudDeviceTokenError(XiaomiCloudError):
    """The account lists the vacuum with a token other than the one of the entry."""

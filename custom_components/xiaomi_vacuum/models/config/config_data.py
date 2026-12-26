"""Data of the config entry."""

from typing import TYPE_CHECKING, NotRequired, TypedDict

if TYPE_CHECKING:
    from .stored_cloud_device import StoredCloudDevice
    from .stored_device_info import StoredDeviceInfo


class XiaomiVacuumConfigData(TypedDict):
    """
    Data of the config entry.

    The keys after ``name`` depend on the release that created the entry and on
    what a setup has learned since. ``cloud_pass_token`` renews the session
    without a new QR code; entries from before it was stored have none.
    """

    host: str
    token: str
    name: NotRequired[str]
    cloud_country: NotRequired[str]
    cloud_ssecurity: NotRequired[str | None]
    cloud_service_token: NotRequired[str | None]
    cloud_user_id: NotRequired[str | None]
    cloud_pass_token: NotRequired[str | None]
    cloud_device_id: NotRequired[str | None]
    device_info: NotRequired[StoredDeviceInfo]
    cloud_device: NotRequired[StoredCloudDevice]

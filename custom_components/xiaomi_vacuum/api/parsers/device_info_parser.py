"""Parser of the identity of the vacuum."""

from typing import TYPE_CHECKING

from ...models import XiaomiVacuumDeviceInfo

if TYPE_CHECKING:
    from xiaomi_vacuum_sdk import DeviceInfo


def parse_device_info(info: DeviceInfo) -> XiaomiVacuumDeviceInfo:
    """Return the identity of the handshake."""
    return XiaomiVacuumDeviceInfo(
        model=info.model,
        mac_address=info.mac_address,
        firmware_version=info.firmware_version,
        hardware_version=info.hardware_version,
    )

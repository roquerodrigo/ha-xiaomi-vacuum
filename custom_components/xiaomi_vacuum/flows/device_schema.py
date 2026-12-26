"""Form that asks which vacuum of the account to add."""

from typing import TYPE_CHECKING

import probatio

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ..models import XiaomiCloudDevice

CONF_DEVICE = "device"


def build_device_schema(devices: Iterable[XiaomiCloudDevice]) -> probatio.Schema:
    """Return the form with the name, the model and the address of each vacuum."""
    return probatio.Schema(
        {
            probatio.Required(CONF_DEVICE): probatio.In(
                {
                    device.device_id: (
                        f"{device.name} ({device.model}) — {device.local_ip or '?'}"
                    )
                    for device in devices
                }
            )
        }
    )

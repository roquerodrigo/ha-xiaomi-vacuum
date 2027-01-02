"""The Dreame ``start-clean`` call that rooms and zones share."""

import json
from typing import TYPE_CHECKING

from ...const import LOGGER
from ..property import Property
from .room_cleaning_error import RoomCleaningError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ...models import JsonValue
    from ..addresses import MiotSegmentCleanAddress
    from .room_cleaning_device import RoomCleaningDevice


async def async_start_dreame_clean(
    device: RoomCleaningDevice,
    action: MiotSegmentCleanAddress,
    work_mode: int,
    selection: str,
    targets: Sequence[Sequence[int]],
) -> None:
    """
    Send ``targets`` in the given order, each one ending with its repeat count.

    The selection repeats the fan speed and water level per target; the current
    settings keep the clean consistent with the app's choice.
    """
    settings = await device.async_read_properties(
        (Property.FAN_SPEED, Property.MOP_WATER_LEVEL)
    )
    fan = settings.get(Property.FAN_SPEED)
    water = settings.get(Property.MOP_WATER_LEVEL)
    if fan is None or water is None:
        msg = "Failed to start cleaning: could not read the fan speed and water level"
        raise RoomCleaningError(msg)
    items: list[JsonValue] = [
        [*target, fan, water, order] for order, target in enumerate(targets, start=1)
    ]
    payload: list[JsonValue] = [
        {"piid": action["mode_piid"], "value": work_mode},
        {
            "piid": action["data_piid"],
            "value": json.dumps({selection: items}, separators=(",", ":")),
        },
    ]
    LOGGER.debug(
        "Calling Dreame start-clean in work mode %s with %s target(s)",
        work_mode,
        len(targets),
    )
    await device.async_call_action_with_params(action, payload)

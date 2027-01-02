"""Room cleaning through the Dreame ``start-clean`` segment mode."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .dreame_start_clean import async_start_dreame_clean
from .room_cleaning import RoomCleaning
from .room_cleaning_error import RoomCleaningError

if TYPE_CHECKING:
    from ..addresses import MiotActionAddress, MiotSegmentCleanAddress
    from .room_cleaning_device import RoomCleaningDevice

_SEGMENT_WORK_MODE = 18
_REPEATS_PER_ROOM = 1


@dataclass(frozen=True, slots=True)
class DreameSegmentClean(RoomCleaning):
    """
    The segment work mode plus a ``{"selects": [[room, repeat, fan, water, order]]}``.

    Dreame-built models acknowledge their spec-published ``start-room-sweep`` but
    ignore it; this is the flow their app uses.
    """

    action: MiotSegmentCleanAddress

    @property
    def actions(self) -> tuple[MiotActionAddress, ...]:
        """The Dreame ``start-clean`` action."""
        return (self.action,)

    async def async_start(
        self,
        device: RoomCleaningDevice,
        segment_ids: list[str],
        room_information: str | None,  # noqa: ARG002
    ) -> None:
        """Clean the rooms in order with the current fan speed and water level."""
        try:
            rooms = [int(segment_id) for segment_id in segment_ids]
        except ValueError as exception:
            msg = f"Failed to clean rooms: invalid room id in {segment_ids}"
            raise RoomCleaningError(msg) from exception
        await async_start_dreame_clean(
            device,
            self.action,
            _SEGMENT_WORK_MODE,
            "selects",
            [[room, _REPEATS_PER_ROOM] for room in rooms],
        )

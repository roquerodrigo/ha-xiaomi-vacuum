"""Zone cleaning through the Dreame ``start-clean`` zone mode."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..room_cleaning import async_start_dreame_clean
from .zone_cleaning import ZoneCleaning

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ...models import CleaningZone
    from ..addresses import MiotSegmentCleanAddress
    from ..room_cleaning import RoomCleaningDevice

_ZONE_WORK_MODE = 19
_REPEATS = (1, 2, 3)


@dataclass(frozen=True, slots=True)
class DreameZoneClean(ZoneCleaning):
    """
    The zone work mode of ``start-clean``, with the zones under ``areas``.

    Each one is ``[left, bottom, right, top, repeat, fan, water, order]`` in map
    millimetres. Unlike the in-house models, the repeats are part of it. The robot
    may still start with another zone than the first.
    """

    action: MiotSegmentCleanAddress

    @property
    def repeats(self) -> tuple[int, ...]:
        """The one to three passes of the app."""
        return _REPEATS

    async def async_start(
        self,
        device: RoomCleaningDevice,
        zones: Sequence[CleaningZone],
        repeats: int | None,
    ) -> None:
        """Clean the zones with the current fan speed and water level."""
        await async_start_dreame_clean(
            device,
            self.action,
            _ZONE_WORK_MODE,
            "areas",
            [
                [zone.left, zone.bottom, zone.right, zone.top, repeats or 1]
                for zone in zones
            ],
        )

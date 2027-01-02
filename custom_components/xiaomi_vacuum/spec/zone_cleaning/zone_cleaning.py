"""How a model without a zone-sweep action starts cleaning zones."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ...models import CleaningZone
    from ..room_cleaning import RoomCleaningDevice


class ZoneCleaning(ABC):
    """
    One way of starting a zone clean.

    The in-house models share the ``start_zone_sweep`` action and need none; a
    model whose firmware cleans zones another way picks a flow with its address.
    """

    @property
    @abstractmethod
    def repeats(self) -> tuple[int, ...]:
        """How many times a zone can be cleaned in one job."""

    @abstractmethod
    async def async_start(
        self,
        device: RoomCleaningDevice,
        zones: Sequence[CleaningZone],
        repeats: int | None,
    ) -> None:
        """Start cleaning ``zones`` in one job."""

"""How a model encodes its cloud map blob."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from xiaomi_vacuum_sdk import MapRenderer, RenderedMap


class MapFormat(ABC):
    """Draws a model's map blob and says where its room list comes from."""

    #: Whether the map lists the rooms, instead of the room-information property.
    carries_rooms: ClassVar[bool]
    #: How far the decoded grid shifts a room id to get the value of its cells.
    room_cell_offset: ClassVar[int] = 0

    @abstractmethod
    def render(
        self, renderer: MapRenderer, raw: bytes, *, model: str, device_id: str
    ) -> RenderedMap | None:
        """Decode and draw ``raw``, or None when the payload holds no drawable map."""

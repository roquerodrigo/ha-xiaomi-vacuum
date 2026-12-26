"""How a model encodes its cloud map blob."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from xiaomi_vacuum_sdk import MapRenderer, RenderedMap


class MapFormat(ABC):
    """Draws a model's map blob and says where its room list comes from."""

    #: Whether the map lists the rooms, instead of the room-information property.
    carries_rooms: ClassVar[bool]

    @property
    def url_endpoints(self) -> tuple[str, ...]:
        """Cloud endpoints that resolve the map object, tried in order."""
        # `_pro` is the only endpoint that works for d109gl; the non-_pro is
        # kept as a first attempt for compatibility with other models.
        return (
            "/v2/home/get_interim_file_url",
            "/v2/home/get_interim_file_url_pro",
        )

    @abstractmethod
    def render(
        self, renderer: MapRenderer, raw: bytes, *, model: str, device_id: str
    ) -> RenderedMap | None:
        """Decode and draw ``raw``, or None when the payload holds no drawable map."""

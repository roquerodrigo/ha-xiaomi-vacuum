"""How a model encodes its cloud map blob."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from xiaomi_vacuum_sdk import MapRenderer, RenderedMap

#: Cloud endpoints that turn a map object name into a download URL for the
#: Xiaomi and Dreame formats. `_pro` is the only one the X20 Max answers; the
#: other is tried first for the models that answer it.
INTERIM_FILE_URL_ENDPOINTS: tuple[str, ...] = (
    "/v2/home/get_interim_file_url",
    "/v2/home/get_interim_file_url_pro",
)


class MapFormat(ABC):
    """Draws a model's map blob and says where its room list comes from."""

    @property
    @abstractmethod
    def carries_rooms(self) -> bool:
        """Whether the map lists the rooms, instead of the room-information property."""

    @property
    def map_url_endpoints(self) -> tuple[str, ...]:
        """Cloud endpoints that resolve the map object name to a URL, tried in order."""
        return INTERIM_FILE_URL_ENDPOINTS

    @abstractmethod
    def render(
        self, renderer: MapRenderer, raw: bytes, *, model: str, device_id: str
    ) -> RenderedMap | None:
        """Decode and draw ``raw``, or None when the payload holds no drawable map."""

"""The Roborock map blob."""

from __future__ import annotations

from typing import TYPE_CHECKING

from xiaomi_vacuum_sdk import MapError, RoborockMapDecoder

from ...const import LOGGER  # noqa: TID252
from .map_format import MapFormat

if TYPE_CHECKING:
    from xiaomi_vacuum_sdk import MapRenderer, RenderedMap

#: The endpoint that resolves the ``robomap/...`` object names of the
#: Roborock-built models, as Xiaomi Cloud Map Extractor reads them.
_ROBOMAP_URL_ENDPOINTS: tuple[str, ...] = ("/home/getmapfileurl",)


class RoborockMapFormat(MapFormat):
    """A gzip stream of the Roborock ``rr`` blocks, named by ``get_map_v1``."""

    @property
    def carries_rooms(self) -> bool:
        """Rooms, when a model has any, come from the room-information property."""
        return False

    @property
    def map_url_endpoints(self) -> tuple[str, ...]:
        """The Roborock map object is resolved by the legacy file URL endpoint."""
        return _ROBOMAP_URL_ENDPOINTS

    def render(
        self,
        renderer: MapRenderer,
        raw: bytes,
        *,
        model: str,  # noqa: ARG002
        device_id: str,  # noqa: ARG002
    ) -> RenderedMap | None:
        """Decode the blob and draw it, or None when it holds no drawable map yet."""
        try:
            map_data = RoborockMapDecoder().decode(raw)
        except MapError as exception:
            LOGGER.debug("Roborock map payload not drawable: %s", exception)
            return None
        return renderer.render_map_data(map_data)

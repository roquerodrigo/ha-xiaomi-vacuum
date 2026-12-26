"""The Roborock map blob."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from xiaomi_vacuum_sdk import (
    MapError,
    MapRenderer,
    Palette,
    RenderOptions,
    RoborockMapDecoder,
)

from ...const import LOGGER  # noqa: TID252
from .map_format import MapFormat

if TYPE_CHECKING:
    from xiaomi_vacuum_sdk import MapData, RenderedMap

#: The default palette draws plain floor, walls and path in one green, so a map
#: without rooms would hide the path: the floor takes the pale teal the palette
#: gives to a room.
_RENDERER = MapRenderer(RenderOptions(palette=Palette(floor=(186, 210, 206))))

#: Empty cells (50 mm each) kept around the mapped area.
_MARGIN = 20


def _trim(map_data: MapData) -> MapData:
    """
    Frame everything the map draws with an even margin.

    The robot sends a grid whose empty surround varies from one map to the
    next, sometimes several meters on two sides only. The frame holds every
    non-empty cell and every position drawn over the grid, so none is cut off.
    """
    width, height, pixels = map_data.width, map_data.height, map_data.pixels
    rows = [pixels[start : start + width] for start in range(0, width * height, width)]
    cells = [
        (column, index)
        for index, row in enumerate(rows)
        if any(row)
        for column in (width - len(row.lstrip(b"\x00")), len(row.rstrip(b"\x00")) - 1)
    ]
    cells += [
        (
            int((x - map_data.origin_x) // map_data.resolution),
            int((y - map_data.origin_y) // map_data.resolution),
        )
        for x, y in _positions(map_data)
    ]
    if not cells:
        return map_data
    columns, lines = zip(*cells, strict=True)
    left, bottom = min(columns) - _MARGIN, min(lines) - _MARGIN
    new_width = max(columns) + _MARGIN + 1 - left
    new_height = max(lines) + _MARGIN + 1 - bottom
    grid = bytearray(new_width * new_height)
    for index, row in enumerate(rows):
        if any(row):
            start = width - len(row.lstrip(b"\x00"))
            used = row.rstrip(b"\x00")[start:]
            offset = (index - bottom) * new_width + start - left
            grid[offset : offset + len(used)] = used
    return replace(
        map_data,
        width=new_width,
        height=new_height,
        origin_x=map_data.origin_x + left * map_data.resolution,
        origin_y=map_data.origin_y + bottom * map_data.resolution,
        pixels=bytes(grid),
    )


def _positions(map_data: MapData) -> list[tuple[float, float]]:
    """Every device position the renderer draws over the grid."""
    points = [*map_data.path, map_data.charger, map_data.vacuum]
    for zone in (*map_data.no_go_zones, *map_data.no_mop_zones, *map_data.zones):
        points.extend(zone.corners())
    positions = [(point.x, point.y) for point in points if point is not None]
    for wall in map_data.virtual_walls:
        positions += [(wall.start_x, wall.start_y), (wall.end_x, wall.end_y)]
    return positions


class RoborockMapFormat(MapFormat):
    """A gzip stream of the Roborock ``rr`` blocks, named by ``get_map_v1``."""

    @property
    def carries_rooms(self) -> bool:
        """Rooms, when a model has any, come from the room-information property."""
        return False

    @property
    def url_endpoints(self) -> tuple[str, ...]:
        """``robomap/...`` objects are resolved by the file URL endpoint."""
        return ("/home/getmapfileurl",)

    def render(
        self,
        renderer: MapRenderer,  # noqa: ARG002
        raw: bytes,
        *,
        model: str,  # noqa: ARG002
        device_id: str,  # noqa: ARG002
    ) -> RenderedMap | None:
        """Decode the blob and draw it, or None when it holds no drawable map."""
        try:
            map_data = RoborockMapDecoder().decode(raw)
        except MapError as exception:
            LOGGER.debug("Roborock map payload not drawable: %s", exception)
            return None
        return _RENDERER.render_map_data(_trim(map_data))

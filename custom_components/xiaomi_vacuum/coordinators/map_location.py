"""Where the vacuum and its dock are on a decoded map."""

from collections import defaultdict
from itertools import pairwise
from math import ceil, dist
from typing import TYPE_CHECKING

from ..models import MapLocation

if TYPE_CHECKING:
    from xiaomi_vacuum_sdk import MapData, MapPoint

    from ..models import MapPosition

# Grid values the SDK draws as rooms; 1 and 2 are floor, the rest is wall.
_ROOM_CELLS = range(3, 64)
_MILLIMETRES_PER_METRE = 1000
# A stroke may drift this far off the driven one when its points are thinned out.
_STROKE_TOLERANCE_MM = 15


def locate(map_data: MapData, room_cell_offset: int) -> MapLocation:
    """Locate the vacuum and its dock, and measure what it cleaned in each room."""
    vacuum = _known(map_data.vacuum)
    return MapLocation(
        vacuum_position=_position(vacuum),
        vacuum_room=(
            _room_at(map_data, vacuum.x, vacuum.y, room_cell_offset)
            if vacuum is not None
            else None
        ),
        charger_position=_position(map_data.charger),
        cleaned_path=_cleaned_path(map_data, room_cell_offset),
        path=_strokes(map_data),
    )


def _strokes(map_data: MapData) -> list[list[int]]:
    """
    Return the cleaned path as ``[x, y, x, y, ...]`` strokes in millimetres.

    A leg the vacuum only drove ends a stroke. Points a straight line covers
    are left out, so a whole job stays small enough for a state attribute.
    """
    strokes: list[list[tuple[float, float]]] = [[]]
    for point in map_data.path:
        if point.travel:
            strokes.append([])
        elif not strokes[-1] or strokes[-1][-1] != (point.x, point.y):
            strokes[-1].append((point.x, point.y))
    return [
        [round(value) for point in _thinned(stroke) for value in point]
        for stroke in strokes
        if len(stroke) > 1
    ]


def _thinned(stroke: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Drop the points within the tolerance of a line (Ramer-Douglas-Peucker)."""
    keep = {0, len(stroke) - 1}
    spans = [(0, len(stroke) - 1)]
    while spans:
        first, last = spans.pop()
        if last - first < 2:  # noqa: PLR2004
            continue
        offsets = [
            _distance_to_leg(point, stroke[first], stroke[last])
            for point in stroke[first + 1 : last]
        ]
        farthest = max(offsets)
        if farthest > _STROKE_TOLERANCE_MM:
            middle = first + 1 + offsets.index(farthest)
            keep.add(middle)
            spans += [(first, middle), (middle, last)]
    return [stroke[index] for index in sorted(keep)]


def _distance_to_leg(
    point: tuple[float, float], start: tuple[float, float], end: tuple[float, float]
) -> float:
    """Distance from a point to the straight leg between two others."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    if not (squared := dx * dx + dy * dy):
        return dist(point, start)
    along = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / squared
    along = min(1.0, max(0.0, along))
    return dist(point, (start[0] + along * dx, start[1] + along * dy))


def _cleaned_path(map_data: MapData, room_cell_offset: int) -> dict[str, float]:
    """
    Metres the vacuum cleaned in each room, leaving out the legs it only drove.

    The path stays on the map until the next job, so the lengths do too.
    """
    lengths: defaultdict[str, float] = defaultdict(float)
    for start, end in pairwise(map_data.path):
        if start.travel or end.travel:
            continue
        length = dist((start.x, start.y), (end.x, end.y))
        # Walk the leg cell by cell: a stroke may cross into the next room.
        steps = max(1, ceil(length / map_data.resolution))
        for step in range(steps):
            part = (step + 0.5) / steps
            x = start.x + (end.x - start.x) * part
            y = start.y + (end.y - start.y) * part
            if (room := _room_at(map_data, x, y, room_cell_offset)) is not None:
                lengths[room] += length / steps
    return {
        room: round(length / _MILLIMETRES_PER_METRE, 1)
        for room, length in sorted(lengths.items(), key=lambda item: int(item[0]))
    }


def _known(vacuum: MapPoint | None) -> MapPoint | None:
    """
    Drop the all-zero position a map carries when the vacuum is not located.

    An S40 Pro sent one after an aborted job. The room at the origin would pass
    for the room of the vacuum.
    """
    if vacuum is None or not (vacuum.x or vacuum.y or vacuum.angle):
        return None
    return vacuum


def _position(point: MapPoint | None) -> MapPosition | None:
    """Round a map point to whole millimetres."""
    if point is None:
        return None
    return {"x": round(point.x), "y": round(point.y)}


def _room_at(
    map_data: MapData, x: float, y: float, room_cell_offset: int
) -> str | None:
    """Return the id of the room at a position, or None off any room."""
    column = int((x - map_data.origin_x) // map_data.resolution)
    row = int((y - map_data.origin_y) // map_data.resolution)
    if not (0 <= column < map_data.width and 0 <= row < map_data.height):
        return None
    cell = map_data.pixels[row * map_data.width + column]
    return str(cell - room_cell_offset) if cell in _ROOM_CELLS else None

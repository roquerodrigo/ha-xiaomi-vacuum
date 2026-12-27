"""Where the vacuum is on a map, and what it cleaned."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .map_position import MapPosition


@dataclass(frozen=True, slots=True)
class MapLocation:
    """
    Where the vacuum and its dock are, and what it cleaned in each room.

    ``cleaned_path`` holds the metres of cleaning path by room id, and ``path``
    that path itself, as ``[x, y, x, y, ...]`` strokes in millimetres.
    """

    vacuum_position: MapPosition | None
    vacuum_room: str | None
    charger_position: MapPosition | None
    cleaned_path: dict[str, float]
    path: list[list[int]]

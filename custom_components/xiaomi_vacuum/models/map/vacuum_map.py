"""A rendered map."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .map_calibration import MapCalibration
    from .map_location import MapLocation
    from .map_room import MapRoom


@dataclass(frozen=True, slots=True)
class VacuumMap:
    """
    One rendered map: the PNG, the geometry it was drawn with and its rooms.

    ``calibration`` is ``None`` for a map stored before it existed. ``rooms`` is
    empty on the models that publish their rooms in a property instead.
    ``location`` is ``None`` for a stored map, where a position would be stale.
    """

    png: bytes
    calibration: MapCalibration | None = None
    rooms: tuple[MapRoom, ...] = ()
    location: MapLocation | None = None

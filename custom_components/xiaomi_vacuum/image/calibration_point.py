"""A pixel paired with a coordinate."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from .point import Point


class CalibrationPoint(TypedDict):
    """One pixel ↔ device-coordinate pair, in the Xiaomi Vacuum Map Card's format."""

    vacuum: Point
    map: Point

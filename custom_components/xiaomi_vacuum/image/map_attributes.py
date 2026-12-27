"""Attributes of the map image."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from ..models import MapCalibration, MapPosition
    from .calibration_point import CalibrationPoint


class MapAttributes(TypedDict):
    """The calibration a map card needs, and where the vacuum is and has cleaned."""

    calibration_points: list[CalibrationPoint] | None
    calibration: MapCalibration | None
    vacuum_position: MapPosition | None
    vacuum_room: str | None
    charger_position: MapPosition | None
    cleaned_path: dict[str, float] | None
    path: list[list[int]] | None

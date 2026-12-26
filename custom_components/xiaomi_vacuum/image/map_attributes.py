"""Attributes of the map image."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from ..models import MapCalibration
    from .calibration_point import CalibrationPoint


class MapAttributes(TypedDict):
    """Attributes letting a map card translate clicks into device coordinates."""

    calibration_points: list[CalibrationPoint] | None
    calibration: MapCalibration | None

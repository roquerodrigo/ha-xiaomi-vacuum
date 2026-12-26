"""Pixels of the served map paired with coordinates of the vacuum."""

from typing import TYPE_CHECKING

from xiaomi_vacuum_sdk import CoordinateSystem

if TYPE_CHECKING:
    from ..models import MapCalibration
    from .calibration_point import CalibrationPoint


def build_calibration_points(calibration: MapCalibration) -> list[CalibrationPoint]:
    """
    Three pixel ↔ millimetre pairs describing the served PNG.

    The projection is the SDK's own ``CoordinateSystem``, rebuilt from the
    stored calibration so the pairs stay the exact inverse of what the
    renderer drew. The pairs are the floor image's top-left, top-right and
    bottom-left corners, which is the three-point form the Xiaomi Vacuum Map
    Card accepts as a ``calibration_source``.
    """
    coordinates = CoordinateSystem(
        origin_x=calibration["origin_x"],
        origin_y=calibration["origin_y"],
        resolution=calibration["resolution"],
        grid_height=calibration["height"],
        scale=calibration["scale"],
        offset=calibration["border"],
    )
    scale = calibration["scale"]
    border = calibration["border"]
    floor_width = calibration["width"] * scale
    floor_height = calibration["height"] * scale
    return [
        _calibration_point(coordinates, border, border),
        _calibration_point(coordinates, border + floor_width, border),
        _calibration_point(coordinates, border, border + floor_height),
    ]


def _calibration_point(
    coordinates: CoordinateSystem, pixel_x: float, pixel_y: float
) -> CalibrationPoint:
    """Project one PNG pixel back onto the device's millimetre frame."""
    point = coordinates.to_device(pixel_x, pixel_y)
    return {
        "map": {"x": round(pixel_x), "y": round(pixel_y)},
        "vacuum": {"x": round(point.x), "y": round(point.y)},
    }

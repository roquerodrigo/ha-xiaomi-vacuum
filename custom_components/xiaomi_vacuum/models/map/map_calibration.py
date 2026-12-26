"""Geometry of a rendered map."""

from typing import TypedDict


class MapCalibration(TypedDict):
    """
    Geometry that maps rendered-map pixels back to device millimetres.

    ``origin_x`` / ``origin_y`` anchor the device grid, ``resolution`` is the
    millimetres per grid cell, ``width`` / ``height`` the grid size, and
    ``scale`` / ``border`` how the renderer enlarged and padded the grid. It is
    stored with the map and published as an attribute as it is.
    """

    origin_x: float
    origin_y: float
    resolution: float
    width: int
    height: int
    scale: float
    border: int

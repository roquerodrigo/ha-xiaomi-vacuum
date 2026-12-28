"""A position on a map."""

from typing import TypedDict


class MapPosition(TypedDict):
    """A position in device millimetres."""

    x: int
    y: int

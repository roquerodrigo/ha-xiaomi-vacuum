"""A position on a map."""

from typing import TypedDict


class MapPosition(TypedDict):
    """A position in device millimetres, with the heading in degrees."""

    x: int
    y: int
    a: int | None

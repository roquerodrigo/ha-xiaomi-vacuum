"""A point of the map."""

from typing import TypedDict


class Point(TypedDict):
    """A 2-D point, in image pixels or device millimetres depending on context."""

    x: int
    y: int

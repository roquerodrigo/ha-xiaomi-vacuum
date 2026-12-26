"""A room of a map."""

from typing import TypedDict


class MapRoom(TypedDict):
    """A room decoded from the map, by the id that room cleaning takes."""

    id: str
    name: str

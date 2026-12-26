"""A home of the account."""

from typing import TypedDict


class HomeEntry(TypedDict):
    """A single home from the ``gethome`` answer."""

    id: int | str
    uid: int | str

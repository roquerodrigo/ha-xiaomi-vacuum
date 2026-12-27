"""Where the parameter of a miIO getter comes from."""

from typing import TypedDict


class MiioParamSource(TypedDict):
    """
    A list in the reply of another getter.

    The getter is sent with the first item of that list, and not at all while the
    list is empty.
    """

    method: str
    key: str
    index: int

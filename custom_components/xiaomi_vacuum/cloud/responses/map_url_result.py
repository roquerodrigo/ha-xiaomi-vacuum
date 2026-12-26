"""The address of a map."""

from typing import NotRequired, TypedDict


class MapUrlResult(TypedDict):
    """``get_interim_file_url`` result: a temporary download URL."""

    url: NotRequired[str]

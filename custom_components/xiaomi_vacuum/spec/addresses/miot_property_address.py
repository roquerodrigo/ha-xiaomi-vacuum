"""Address of a MIoT property."""

from typing import TypedDict


class MiotPropertyAddress(TypedDict):
    """``{siid, piid}`` address of a MIoT property."""

    siid: int
    piid: int

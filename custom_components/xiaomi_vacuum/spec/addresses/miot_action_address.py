"""Address of a MIoT action."""

from typing import TypedDict


class MiotActionAddress(TypedDict):
    """``{siid, aiid}`` address of a MIoT action."""

    siid: int
    aiid: int

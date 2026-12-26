"""Address of a MIoT event."""

from typing import TypedDict


class MiotEventAddress(TypedDict):
    """``{siid, eiid}`` address of a MIoT event."""

    siid: int
    eiid: int

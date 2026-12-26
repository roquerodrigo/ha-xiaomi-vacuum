"""A fault the Xiaomi account keeps in its message feed."""

from typing import NotRequired, TypedDict


class FaultEvent(TypedDict):
    """One event of the answer of ``refresh_fault_history``."""

    code: int
    text: NotRequired[str]
    timestamp: NotRequired[int]

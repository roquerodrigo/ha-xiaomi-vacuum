"""The start of a sign-in by QR code."""

from typing import NotRequired, TypedDict


class QrStart(TypedDict):
    """``loginUrl`` answer: the image, the long-poll URL and how long it waits."""

    qr: str
    lp: str
    timeout: NotRequired[int]

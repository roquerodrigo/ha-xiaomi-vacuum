"""The fault as the sensors tell it."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReportedFault:
    """
    A fault of a poll, with its text when the Xiaomi account has one.

    ``code`` is 0 when the vacuum is healthy and ``None`` when it did not tell.
    ``raw_codes`` has every code of that poll.
    """

    code: int | None
    raw_codes: tuple[int, ...] | None = None
    text: str | None = None

"""What the auto-wash dock reports."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StationStatus:
    """The working mode of the dock and its counters."""

    mode: int | None
    runtime: int | None
    total_time: int | None

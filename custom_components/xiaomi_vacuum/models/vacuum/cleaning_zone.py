"""Rectangular cleaning zone in the vacuum's map coordinates."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CleaningZone:
    """Axis-aligned rectangle in map millimetres."""

    left: int
    bottom: int
    right: int
    top: int

    @property
    def is_empty(self) -> bool:
        """Whether the rectangle has no area to clean."""
        return self.left == self.right or self.bottom == self.top

"""Custom cleaning saved in the Mi Home app."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CustomCleaning:
    """A named cleaning preset the robot stores and runs by its identifier."""

    identifier: int
    name: str

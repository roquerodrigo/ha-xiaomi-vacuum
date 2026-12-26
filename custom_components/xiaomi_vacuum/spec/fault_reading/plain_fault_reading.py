"""A live fault published as a plain integer code."""

from typing import TYPE_CHECKING

from .fault_reading import FaultReading

if TYPE_CHECKING:
    from collections.abc import Mapping

    from xiaomi_vacuum_sdk import PropertyValue


class PlainFaultReading(FaultReading):
    """A ``fault`` property holding one code, 0 when healthy (S20+, X20+)."""

    def raw_codes(self, values: Mapping[str, PropertyValue]) -> tuple[int, ...] | None:
        """Return the numeric code before model-specific filtering."""
        value = values.get("fault")
        if type(value) is not int or value < 0:
            return None
        return (value,) if value else ()

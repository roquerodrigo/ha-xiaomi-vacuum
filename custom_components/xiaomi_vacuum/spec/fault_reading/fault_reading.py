"""How a model publishes its live fault."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from xiaomi_vacuum_sdk import PropertyValue


class FaultReading(ABC):
    """Decodes the polled fault property and selects the primary code."""

    @abstractmethod
    def raw_codes(self, values: Mapping[str, PropertyValue]) -> tuple[int, ...] | None:
        """Return reported positive codes, or None when unknown."""

    @staticmethod
    def primary_code(
        codes: tuple[int, ...] | None,
        ignored: frozenset[int],
        notices: frozenset[int],
    ) -> int | None:
        """
        Return the primary code: 0 when healthy, None when not reported.

        Codes in ``ignored`` are the model's phantom faults and never count; a
        real fault wins over a code in ``notices`` when both are published.
        """
        if codes is None:
            return None
        active = [code for code in codes if code not in ignored]
        active.sort(key=lambda code: code in notices)
        return active[0] if active else 0

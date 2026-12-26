"""A live fault published as a JSON list of fault ids."""

import json
from typing import TYPE_CHECKING

from .fault_reading import FaultReading

if TYPE_CHECKING:
    from collections.abc import Mapping

    from xiaomi_vacuum_sdk import PropertyValue


class FaultIdsReading(FaultReading):
    """
    The X20 Max ``Fault Ids`` property: ``{"ts": ..., "fault": [<codes>]}``.

    A healthy robot publishes either ``[0]`` or an empty list; both are observed
    on real hardware, so both count as no active fault. The ``Device Fault``
    property next to it is not used: it misses faults the list carries.
    """

    def raw_codes(self, values: Mapping[str, PropertyValue]) -> tuple[int, ...] | None:
        """Decode the reported list, preserving device order."""
        raw = values.get("fault_ids")
        if not isinstance(raw, str):
            return None
        try:
            payload = json.loads(raw)
        except ValueError:
            return None
        if not isinstance(payload, dict):
            return None
        ids = payload.get("fault")
        if not isinstance(ids, list):
            return None
        if any(type(code) is not int or code < 0 for code in ids):
            return None
        return tuple(code for code in ids if code > 0)

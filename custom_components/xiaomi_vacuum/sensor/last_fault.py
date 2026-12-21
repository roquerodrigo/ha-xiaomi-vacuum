"""Latched last-fault sensor for xiaomi_vacuum."""

from __future__ import annotations

from homeassistant.const import EntityCategory

from ..spec import Property  # noqa: TID252
from .property_base import _XiaomiVacuumPropertySensor


class XiaomiVacuumLastFaultSensor(_XiaomiVacuumPropertySensor):
    """
    Last fault code the robot raised, kept after the fault clears.

    The live error sensors only see a fault that is still active at a poll; this
    one keeps a fault that came and went between two polls. It never returns to
    0 on its own, so it tells which fault happened last, not whether one is
    active now.
    """

    _attr_translation_key = "last_fault"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    _property_name = Property.LAST_FAULT

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Expose the localized text of the code, when the cloud has one."""
        return {"fault_text": self.coordinator.data.get("last_fault_text")}

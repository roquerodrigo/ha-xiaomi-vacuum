"""Device fault sensor for xiaomi_vacuum."""

from .fault_base import _XiaomiVacuumFaultSensor


class XiaomiVacuumErrorSensor(_XiaomiVacuumFaultSensor):
    """
    The active fault in words, ``OK`` when there is none.

    The vacuum reports a code, and Xiaomi publishes no table of their texts. The
    account has the text of a fault that was raised, already in its language. A fault
    without one is ``Error <code>``. Automations compare the state with both of these,
    so they are the same in every language.
    """

    _attr_translation_key = "error"
    _attr_icon = "mdi:alert-circle"

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_error"

    @property
    def native_value(self) -> str | None:
        """Return the text of the fault, ``OK`` when healthy, or its code."""
        fault = self._fault
        if fault is None or fault.code is None:
            return None
        if fault.code == 0:
            return "OK"
        return fault.text or f"Error {fault.code}"

    @property
    def extra_state_attributes(self) -> dict[str, int | None]:
        """Keep the raw numeric fault code available."""
        return {"fault_code": self._fault.code if self._fault else None}

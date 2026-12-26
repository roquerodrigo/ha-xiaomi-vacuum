"""Device fault sensor for xiaomi_vacuum."""

from homeassistant.components.sensor import SensorEntity

from ..entities import XiaomiVacuumEntity


class XiaomiVacuumErrorSensor(XiaomiVacuumEntity, SensorEntity):
    """
    Device fault sensor (live Fault Ids, siid 2 / piid 66).

    The device reports a numeric fault code. There is no static code->text
    table for this model anywhere in Xiaomi's ecosystem; the human-readable,
    already-localized text is delivered by the cloud as a device message and
    resolved by the coordinator into ``fault_text``. Shows ``OK`` when there is
    no fault, the localized text when available, or ``Error <code>`` otherwise.
    The raw code is always exposed as the ``fault_code`` attribute.
    """

    _attr_translation_key = "error"
    _attr_icon = "mdi:alert-circle"

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_error"

    @property
    def native_value(self) -> str | None:
        """Return localized fault text, ``OK`` when healthy, or ``Error <code>``."""
        data = self.coordinator.data
        if data.fault is None:
            return None
        if data.fault == 0:
            return "OK"
        return data.fault_text or f"Error {data.fault}"

    @property
    def extra_state_attributes(self) -> dict[str, int | None]:
        """Keep the raw numeric fault code available."""
        return {"fault_code": self.coordinator.data.fault}

"""Raw device fault-code sensor for xiaomi_vacuum."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory

from ..entities import XiaomiVacuumEntity


class XiaomiVacuumErrorCodeSensor(XiaomiVacuumEntity, SensorEntity):
    """Raw fault code from live Fault Ids (siid 2 / piid 66); 0 means no error."""

    _attr_translation_key = "error_code"
    _attr_icon = "mdi:numeric"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_error_code"

    @property
    def native_value(self) -> int | None:
        """Return the numeric fault code (0 = no error)."""
        return self.coordinator.data.fault

    @property
    def extra_state_attributes(self) -> dict[str, list[int] | str | None]:
        """Expose live fault codes and their localized primary text."""
        codes = self.coordinator.data.raw_fault_codes
        return {
            "raw_fault_codes": list(codes) if codes is not None else None,
            "active_fault_codes": self.spec.active_fault_codes(codes),
            "ignored_fault_codes": self.spec.reported_ignored_fault_codes(codes),
            "fault_text": self.coordinator.data.fault_text,
        }

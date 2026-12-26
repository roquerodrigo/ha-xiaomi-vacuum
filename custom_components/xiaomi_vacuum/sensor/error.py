"""Device fault sensor for xiaomi_vacuum."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.translation import async_get_cached_translations

from ..const import DOMAIN
from ..entities import XiaomiVacuumEntity

# The same in every language: automations compare the state with it.
_HEALTHY = "OK"


class XiaomiVacuumErrorSensor(XiaomiVacuumEntity, SensorEntity):
    """
    The active fault in words, ``OK`` when there is none.

    The vacuum reports a code, and Xiaomi publishes no table of their texts. The
    account has the text of a fault that was raised, already in its language. Until
    it comes, or without an account, the state has the code.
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
        state = self.coordinator.data
        if state.fault is None:
            return None
        if state.fault == 0:
            return _HEALTHY
        return state.fault_text or self._describe(state.fault)

    @property
    def extra_state_attributes(self) -> dict[str, int | None]:
        """Keep the raw numeric fault code available."""
        return {"fault_code": self.coordinator.data.fault}

    def _describe(self, code: int) -> str:
        """Return the name of a fault that has no text, in the language of the user."""
        texts = async_get_cached_translations(
            self.hass, self.hass.config.language, "common", DOMAIN
        )
        label = texts.get(f"component.{DOMAIN}.common.fault_without_text")
        return label.format(code=code) if label else str(code)

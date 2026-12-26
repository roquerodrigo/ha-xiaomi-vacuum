"""Last-fault sensor for xiaomi_vacuum, kept after the fault clears."""

from typing import TYPE_CHECKING

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.restore_state import RestoredExtraData, RestoreEntity

from ..entities import XiaomiVacuumEntity

if TYPE_CHECKING:
    from ..coordinators import XiaomiVacuumStateCoordinator
    from ..models import VacuumState


class XiaomiVacuumLastFaultSensor(XiaomiVacuumEntity, SensorEntity, RestoreEntity):
    """
    Last fault code the robot raised, kept after the fault clears.

    It follows the same live fault as the error code sensor, which returns to 0
    within seconds when the robot recovers by itself; this one tells which fault
    happened last, not whether one is active now. It is kept here, across
    restarts too, because the robot does not publish a reliable last fault.
    """

    _attr_translation_key = "last_fault"
    _attr_icon = "mdi:alert-circle-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: XiaomiVacuumStateCoordinator) -> None:
        """Start without a fault."""
        super().__init__(coordinator)
        self._kept_code = 0
        self._kept_text: str | None = None

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_last_fault"

    async def async_added_to_hass(self) -> None:
        """Restore the kept fault, then take a newer one from the first poll."""
        await super().async_added_to_hass()
        if (stored := await self.async_get_last_extra_data()) is not None:
            restored = stored.as_dict()
            self._kept_code = restored["code"]
            self._kept_text = restored["text"]
        self._keep_fault()

    @property
    def extra_restore_state_data(self) -> RestoredExtraData:
        """Store the kept fault, which the state lacks while unavailable."""
        return RestoredExtraData({"code": self._kept_code, "text": self._kept_text})

    @callback
    def _handle_coordinator_update(self) -> None:
        """Keep a new fault before writing the state."""
        self._keep_fault()
        super()._handle_coordinator_update()

    def _keep_fault(self) -> None:
        """Keep the live fault and its text, unless the robot reports none."""
        # None until the first successful poll, when set up with the robot offline.
        data: VacuumState | None = self.coordinator.data
        if data is not None and data.fault and data.fault != self._kept_code:
            self._kept_code = data.fault
            self._kept_text = None
        # The text may come after the robot recovered.
        text = self.coordinator.known_fault_text(self._kept_code)
        if text is None and data is not None and data.fault == self._kept_code:
            text = data.fault_text
        if text is not None:
            self._kept_text = text

    @property
    def native_value(self) -> int:
        """Return the kept fault code, 0 before any fault."""
        return self._kept_code

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Expose the localized text of the code, when the cloud has one."""
        return {"fault_text": self._kept_text}

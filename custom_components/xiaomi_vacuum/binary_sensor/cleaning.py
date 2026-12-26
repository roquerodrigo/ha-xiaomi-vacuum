"""Cleaning-in-progress binary sensor for xiaomi_vacuum."""

from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import STATE_OFF, STATE_ON, EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.restore_state import RestoreEntity

from ..entities import XiaomiVacuumEntity
from ..spec import CleaningJobSignal

if TYPE_CHECKING:
    from ..coordinators import XiaomiVacuumStateCoordinator
    from ..models import VacuumState


class XiaomiVacuumCleaningBinarySensor(
    XiaomiVacuumEntity, BinarySensorEntity, RestoreEntity
):
    """
    Whether a cleaning job is underway, from its start until the vacuum is done.

    Unlike the vacuum activity, it stays on through the pauses inside a job
    (mop washes, mid-job recharges, a user pause). Statuses the device reports
    both mid-job and after the job ends keep the previous verdict, which is
    restored across restarts so a job ending inside such a status is not lost.
    Models publishing a task status (X20+) decide from it instead, see
    :meth:`ModelSpec.cleaning_job_signal`.
    """

    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "cleaning"

    def __init__(self, coordinator: XiaomiVacuumStateCoordinator) -> None:
        """Start without a verdict."""
        super().__init__(coordinator)
        self._cleaning_in_progress: bool | None = None

    @property
    def unique_id(self) -> str:
        """Return a stable unique id for this entity."""
        return f"{self.coordinator.config_entry.entry_id}_cleaning"

    @property
    def is_on(self) -> bool | None:
        """Return True while a cleaning job is underway, None when unknown."""
        return self._cleaning_in_progress

    async def async_added_to_hass(self) -> None:
        """Restore the last verdict, then reconcile it with the current status."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is not None and last_state.state in (STATE_ON, STATE_OFF):
            self._cleaning_in_progress = last_state.state == STATE_ON
        self._follow_status()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Update the verdict from the freshly polled status."""
        self._follow_status()
        super()._handle_coordinator_update()

    def _follow_status(self) -> None:
        # ``data`` stays None until the first successful poll, which an entry
        # set up while the vacuum is offline has not had yet.
        data: VacuumState | None = self.coordinator.data
        if data is None:
            return
        signal = self.spec.cleaning_job_signal(data.status, data.task_status)
        if signal is CleaningJobSignal.IN_PROGRESS:
            self._cleaning_in_progress = True
        elif signal is CleaningJobSignal.FINISHED:
            self._cleaning_in_progress = False

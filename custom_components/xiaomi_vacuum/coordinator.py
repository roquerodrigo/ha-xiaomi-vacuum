"""DataUpdateCoordinator for xiaomi_vacuum."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    XiaomiVacuumApiClientCommunicationError,
    XiaomiVacuumApiClientError,
)
from .cloud import XiaomiCloudAuthError
from .const import DOMAIN, LOGGER
from .data import VacuumState
from .repairs import async_clear_cannot_connect, async_raise_cannot_connect
from .spec import CleaningJobSignal

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .cloud import XiaomiCloud
    from .data import XiaomiVacuumConfigEntry
    from .spec import ModelSpec

UPDATE_INTERVAL = timedelta(seconds=30)
# Faster while a job runs, so short-lived faults and dock steps are not missed.
CLEANING_UPDATE_INTERVAL = timedelta(seconds=10)


class XiaomiVacuumDataUpdateCoordinator(DataUpdateCoordinator[VacuumState]):
    """Coordinator polling the vacuum's MIoT properties."""

    config_entry: XiaomiVacuumConfigEntry

    def __init__(
        self, hass: HomeAssistant, config_entry: XiaomiVacuumConfigEntry
    ) -> None:
        """Initialize."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
            config_entry=config_entry,
        )
        # Set after the cloud session resolves (see __init__.py); when present,
        # non-zero fault codes are enriched with their localized text.
        self.cloud: XiaomiCloud | None = None

    @property
    def spec(self) -> ModelSpec:
        """The active model's MIoT spec."""
        return self.config_entry.runtime_data.spec

    async def _async_update_data(self) -> VacuumState:
        """Fetch all mapped properties from the device."""
        try:
            data = await self.config_entry.runtime_data.client.async_get_state()
        except XiaomiVacuumApiClientCommunicationError as exception:
            # Raised on the first failure: the robot being powered off is a
            # normal scenario worth surfacing in Settings → Repairs.
            async_raise_cannot_connect(self.hass, self.config_entry)
            raise UpdateFailed(exception) from exception
        except XiaomiVacuumApiClientError as exception:
            # Not a connectivity problem — fail the update without pointing
            # the user at their network.
            raise UpdateFailed(exception) from exception
        async_clear_cannot_connect(self.hass, self.config_entry)
        fault_codes = self.spec.raw_fault_codes(data)
        data["raw_fault_codes"] = fault_codes
        data["fault"] = self.spec.primary_fault_code(fault_codes)
        if text := await self._fault_text(data.get("fault")):
            data["fault_text"] = text
        if text := await self._fault_text(data.get("last_fault")):
            data["last_fault_text"] = text
        self._log_new_last_fault(data)
        self._follow_cleaning_job(data)
        return data

    async def _fault_text(self, code: int | None) -> str | None:
        """Return the localized text for a non-zero fault code, if available."""
        if self.cloud is None or not isinstance(code, int) or code == 0:
            return None
        try:
            return await self.cloud.async_fault_text(code)
        except XiaomiCloudAuthError:
            # The stored session expired mid-run: prompt reauth (HA dedupes
            # concurrent flows) but keep the local state update healthy.
            self.config_entry.async_start_reauth(self.hass)
            return None

    def _log_new_last_fault(self, data: VacuumState) -> None:
        """Log a fault the robot raised since the previous poll, even if cleared."""
        previous = self.data.get("last_fault") if self.data else None
        current = data.get("last_fault")
        if not isinstance(previous, int) or not isinstance(current, int):
            return
        if current in {0, previous}:
            return
        LOGGER.warning(
            "Vacuum raised fault %s: %s",
            current,
            data.get("last_fault_text", "no text from the Xiaomi cloud"),
        )

    def _follow_cleaning_job(self, data: VacuumState) -> None:
        """Poll faster while a cleaning job runs; keep the cadence if unsure."""
        signal = self.spec.cleaning_job_signal(
            data.get("status"), data.get("task_status")
        )
        if signal is CleaningJobSignal.INCONCLUSIVE:
            return
        self.update_interval = (
            CLEANING_UPDATE_INTERVAL
            if signal is CleaningJobSignal.IN_PROGRESS
            else UPDATE_INTERVAL
        )

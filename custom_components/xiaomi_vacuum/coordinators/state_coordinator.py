"""Coordinator that polls the state of the vacuum."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from ..api import (
    XiaomiVacuumApiClientCommunicationError,
    XiaomiVacuumApiClientError,
)
from ..cloud import XiaomiCloudAuthError
from ..const import DOMAIN, LOGGER
from ..issues import (
    async_create_cannot_connect_issue,
    async_delete_cannot_connect_issue,
)
from ..spec import CleaningJobSignal, EntityKey

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import CALLBACK_TYPE, HomeAssistant

    from ..api import XiaomiVacuumApiClient
    from ..cloud import XiaomiCloud
    from ..models import (
        CustomCleaning,
        VacuumState,
        XiaomiVacuumConfigEntry,
        XiaomiVacuumDeviceInfo,
    )
    from ..spec import ModelSpec

UPDATE_INTERVAL = timedelta(seconds=30)
# Faster while a job runs, so short-lived faults and dock steps are not missed.
CLEANING_UPDATE_INTERVAL = timedelta(seconds=10)
# The vacuum takes 1 to 2 s to show what a command did.
READ_AFTER_COMMAND_DELAY = timedelta(seconds=5)


class XiaomiVacuumStateCoordinator(DataUpdateCoordinator["VacuumState"]):
    """
    Poll the properties of one vacuum.

    ``device_info`` is the last identity the vacuum reported. ``cloud`` is the
    account of the entry, if it has one, which knows the text of each fault.
    """

    config_entry: XiaomiVacuumConfigEntry

    def __init__(  # noqa: PLR0913 -- what the poll needs, each from its own package
        self,
        hass: HomeAssistant,
        config_entry: XiaomiVacuumConfigEntry,
        *,
        client: XiaomiVacuumApiClient,
        spec: ModelSpec,
        device_info: XiaomiVacuumDeviceInfo,
        cloud: XiaomiCloud | None = None,
    ) -> None:
        """Initialize the coordinator at the pace of a parked vacuum."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self.spec = spec
        self.device_info = device_info
        self.cloud = cloud
        #: What the Mi Home app has saved, offered by the ``start_custom_cleaning``.
        self.custom_cleanings: tuple[CustomCleaning, ...] = ()
        self._client = client
        self._cancel_read: CALLBACK_TYPE | None = None

    @callback
    def async_schedule_read(self) -> None:
        """Read the vacuum a moment after the last of the commands it got."""
        if self._cancel_read is not None:
            self._cancel_read()
            self._cancel_read = None
        if not self._shutdown_requested:
            self._cancel_read = async_call_later(
                self.hass, READ_AFTER_COMMAND_DELAY, self._async_read_after_command
            )

    @callback
    def _async_read_after_command(self, _now: datetime) -> None:
        self._cancel_read = None
        self.config_entry.async_create_background_task(
            self.hass, self.async_refresh(), f"{DOMAIN}_read_after_command"
        )

    async def async_shutdown(self) -> None:
        """Stop the polls and the read that waits for a command."""
        await super().async_shutdown()
        if self._cancel_read is not None:
            self._cancel_read()
            self._cancel_read = None

    async def _async_update_data(self) -> VacuumState:
        """Read the polled properties of the model."""
        try:
            state = await self._client.async_get_state()
        except XiaomiVacuumApiClientCommunicationError as exception:
            # On the first failure: a powered-off robot is worth telling about.
            async_create_cannot_connect_issue(self.hass, self.config_entry)
            raise _failed(exception) from exception
        except XiaomiVacuumApiClientError as exception:
            raise _failed(exception) from exception
        async_delete_cannot_connect_issue(self.hass, self.config_entry)
        if text := await self._async_fault_text(state.fault):
            state = replace(state, fault_text=text)
        self._log_new_fault(state)
        self._follow_cleaning_job(state)
        return state

    async def _async_fault_text(self, code: int | None) -> str | None:
        """Return the localized text for a non-zero fault code, if available."""
        if self.cloud is None or not code:
            return None
        try:
            return await self.cloud.async_fault_text(code)
        except XiaomiCloudAuthError:
            # The stored session expired mid-run: prompt reauth (HA dedupes
            # concurrent flows) but keep the local state update healthy.
            self.config_entry.async_start_reauth(self.hass)
            return None

    def _log_new_fault(self, state: VacuumState) -> None:
        """Log a fault that became active since the previous poll."""
        if EntityKey.LAST_FAULT_SENSOR not in self.spec.entities:
            return
        previous: VacuumState | None = self.data
        if previous is None or previous.fault is None:
            return
        if not state.fault or state.fault == previous.fault:
            return
        LOGGER.warning(
            "Vacuum raised fault %s: %s",
            state.fault,
            state.fault_text or "no text from the Xiaomi cloud",
        )

    def _follow_cleaning_job(self, state: VacuumState) -> None:
        """Poll faster while a cleaning job runs; keep the cadence if unsure."""
        signal = self.spec.cleaning_job_signal(state.status, state.task_status)
        if signal is CleaningJobSignal.INCONCLUSIVE:
            return
        self.update_interval = (
            CLEANING_UPDATE_INTERVAL
            if signal is CleaningJobSignal.IN_PROGRESS
            else UPDATE_INTERVAL
        )


def _failed(exception: XiaomiVacuumApiClientError) -> UpdateFailed:
    """Return the failure of a poll with its reason, translated."""
    return UpdateFailed(
        translation_domain=DOMAIN,
        translation_key="update_failed",
        translation_placeholders={"error": str(exception)},
    )

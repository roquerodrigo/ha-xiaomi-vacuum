"""Coordinator that polls the state of the vacuum."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)

from ..api import (
    XiaomiVacuumApiClientCommunicationError,
    XiaomiVacuumApiClientError,
)
from ..cloud import XiaomiCloudAuthError
from ..const import DOMAIN, LOGGER
from ..identity import async_store_device_info
from ..issues import (
    async_create_cannot_connect_issue,
    async_delete_cannot_connect_issue,
)
from ..models import ReportedFault
from ..spec import CleaningJobSignal, EntityKey, get_spec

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
# A vacuum on the network answers its first poll in a second or two.
_FIRST_POLL_PATIENCE_SECONDS = 5


class XiaomiVacuumStateCoordinator(DataUpdateCoordinator["VacuumState"]):
    """
    Poll the properties of one vacuum.

    A failed poll makes the entities unavailable at once, with no grace period: a
    vacuum that left the network is itself the news.

    ``device_info`` is the last identity the vacuum reported, checked by the first
    poll that it answers unless ``is_identified``. ``cloud`` is the account of the
    entry, if it has one, which knows the text of each fault.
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
        is_identified: bool,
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
        self._is_identified = is_identified
        self._last_fault: int | None = None
        #: A new fault that waits for its text to be reported.
        self._unexplained_fault: ReportedFault | None = None
        self._fault_text_task: asyncio.Task[None] | None = None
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

    async def async_start(self) -> None:
        """
        Make the first poll, waiting only for a vacuum that answers.

        One that is off takes most of a minute to be given up. Its entities exist
        meanwhile, unavailable, and the poll goes on without them.
        """
        poll = self.config_entry.async_create_background_task(
            self.hass, self.async_refresh(), f"{DOMAIN}_first_poll"
        )
        await asyncio.wait({poll}, timeout=_FIRST_POLL_PATIENCE_SECONDS)

    async def _async_update_data(self) -> VacuumState:
        """Read the polled properties of the model."""
        try:
            if not self._is_identified:
                await self._async_identify()
            state = await self._client.async_get_state()
        except XiaomiVacuumApiClientCommunicationError as exception:
            # On the first failure: a powered-off robot is worth telling about.
            async_create_cannot_connect_issue(self.hass, self.config_entry)
            raise _failed(UpdateFailedUnreachable, exception) from exception
        except XiaomiVacuumApiClientError as exception:
            raise _failed(UpdateFailed, exception) from exception
        async_delete_cannot_connect_issue(self.hass, self.config_entry)
        self._follow_cleaning_job(state)
        previous: VacuumState | None = self.data
        return replace(
            state, reported_fault=previous.reported_fault if previous else None
        )

    async def _async_identify(self) -> None:
        """
        Check who the vacuum is, since the entities come from its last identity.

        The firmware is updated in the device registry. Another model has other
        entities, so the entry loads again.
        """
        try:
            device_info = await self._client.async_get_info()
        except XiaomiVacuumApiClientCommunicationError:
            raise
        except XiaomiVacuumApiClientError as exception:
            LOGGER.debug("The vacuum did not tell its identity: %s", exception)
            return
        self._is_identified = True
        async_store_device_info(self.hass, self.config_entry, device_info)
        if get_spec(device_info.model) is not self.spec:
            LOGGER.info("The vacuum is now a %s; loading it again", device_info.model)
            self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)
            msg = f"The vacuum is now a {device_info.model}"
            raise XiaomiVacuumApiClientError(msg)
        self.device_info = device_info
        registry = dr.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(
            registry, self.config_entry.entry_id
        ):
            registry.async_update_device(
                device.id,
                sw_version=device_info.firmware_version,
                hw_version=device_info.hardware_version,
            )

    @callback
    def _async_refresh_finished(self) -> None:
        """
        Report the fault of a poll, a new one only once its text was looked up.

        The sensors change once for each fault, and the poll waits for no cloud.
        """
        super()._async_refresh_finished()
        state: VacuumState | None = self.data
        if not self.last_update_success or state is None:
            return
        if state.fault:
            self._last_fault = state.fault
        if self._unexplained_fault is None:
            fault = ReportedFault(state.fault, state.raw_fault_codes)
            if fault.code:
                fault = replace(fault, text=self.known_fault_text(fault.code))
            shown = state.reported_fault
            is_new = shown is None or shown.code != fault.code
            if self.cloud is not None and fault.code and is_new and not fault.text:
                self._unexplained_fault = fault
            else:
                self._report_fault(fault)
        self._look_up_fault_text()

    def _look_up_fault_text(self) -> None:
        """Ask for the text that is missing, unless one is being asked for."""
        if self._fault_text_task is not None and not self._fault_text_task.done():
            return
        code = self.data.fault
        if self._unexplained_fault is not None:
            code = self._unexplained_fault.code
        elif EntityKey.LAST_FAULT_SENSOR in self.spec.entities:
            # It keeps the last fault, whose text may come after the recovery.
            code = self._last_fault
        if self.cloud is not None and code and not self.known_fault_text(code):
            self._fault_text_task = self.config_entry.async_create_background_task(
                self.hass,
                self._async_look_up_fault_text(self.cloud, code),
                f"{DOMAIN}_fault_text",
            )

    async def _async_look_up_fault_text(self, cloud: XiaomiCloud, code: int) -> None:
        """Ask the account for the text of a fault, then report the one that waits."""
        try:
            await self._async_ask_for_fault_text(cloud, code)
            waiting = self._unexplained_fault
            if waiting is not None and waiting.code and waiting.code != code:
                # It was raised meanwhile.
                await self._async_ask_for_fault_text(cloud, waiting.code)
        finally:
            fault = self._unexplained_fault or self.data.reported_fault
            self._unexplained_fault = None
            if fault is not None and fault.code:
                text = self.known_fault_text(fault.code)
                self._report_fault(replace(fault, text=text))
            # Not async_set_updated_data, which would postpone the next poll. The
            # last fault may have got its text even when none is active any more.
            self.async_update_listeners()

    async def _async_ask_for_fault_text(self, cloud: XiaomiCloud, code: int) -> None:
        try:
            await cloud.async_fault_text(code)
        except XiaomiCloudAuthError:
            # Home Assistant opens a single form, however often it is asked to.
            self.config_entry.async_start_reauth(self.hass)

    def _report_fault(self, fault: ReportedFault) -> None:
        """Hand a fault to the sensors, telling the log about a new one."""
        previous = self.data.reported_fault
        self.data = replace(self.data, reported_fault=fault)
        if (
            EntityKey.LAST_FAULT_SENSOR in self.spec.entities
            and previous is not None
            and previous.code is not None
            and fault.code
            and fault.code != previous.code
        ):
            LOGGER.warning(
                "Vacuum raised fault %s: %s",
                fault.code,
                fault.text or "no text from the Xiaomi cloud",
            )

    def known_fault_text(self, code: int) -> str | None:
        """Return the text of a fault, if the account has told it already."""
        return self.cloud.known_fault_text(code) if self.cloud is not None else None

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


def _failed[Failure: UpdateFailed](
    failure: type[Failure], exception: XiaomiVacuumApiClientError
) -> Failure:
    """Return the failure of a poll with its reason, translated."""
    return failure(
        translation_domain=DOMAIN,
        translation_key="update_failed",
        translation_placeholders={"error": str(exception)},
    )

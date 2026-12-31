"""Coordinator that keeps the custom cleanings saved in the Mi Home app."""

from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)

from ..api import (
    XiaomiVacuumApiClientCommunicationError,
    XiaomiVacuumApiClientError,
)
from ..const import DOMAIN, LOGGER

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from ..api import XiaomiVacuumApiClient
    from ..models import CustomCleaning, VacuumState, XiaomiVacuumConfigEntry
    from .state_coordinator import XiaomiVacuumStateCoordinator

CUSTOM_CLEANINGS_UPDATE_INTERVAL = timedelta(minutes=5)


class XiaomiVacuumCustomCleaningCoordinator(
    DataUpdateCoordinator["tuple[CustomCleaning, ...] | None"]
):
    """
    Read the list of custom cleanings, apart from the poll of the state.

    The list grows with every cleaning saved, and would push the reply of that poll
    past a single datagram. The data is ``None`` until the vacuum tells its list, and
    a reply that cannot be read keeps the last one.
    """

    config_entry: XiaomiVacuumConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: XiaomiVacuumConfigEntry,
        *,
        client: XiaomiVacuumApiClient,
        state_coordinator: XiaomiVacuumStateCoordinator,
    ) -> None:
        """Initialize the coordinator, which first reads when the vacuum answers."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN}_custom_cleanings",
            update_interval=CUSTOM_CLEANINGS_UPDATE_INTERVAL,
            always_update=False,
        )

        self._client = client
        self._state_coordinator = state_coordinator

        self._was_answering = False

    @callback
    def async_follow_vacuum(self) -> None:
        """Read the list as soon as the vacuum answers, at the start or back online."""
        is_answering = self._is_vacuum_answering
        if is_answering and not self._was_answering:
            self.config_entry.async_create_background_task(
                self.hass, self.async_refresh(), f"{DOMAIN}_custom_cleanings_refresh"
            )

        self._was_answering = is_answering

    async def async_start_cleaning(
        self, name: str, is_wanted: Callable[[CustomCleaning], bool]
    ) -> None:
        """
        Start the wanted cleaning, looked for in what is saved now.

        ``name`` is what the person asked for, told when the vacuum does not have it.
        """
        cleanings = await self._client.async_get_custom_cleanings()
        if cleanings is None:
            cleanings = self.data or ()
        else:
            self.async_set_updated_data(cleanings)

        cleaning = next(filter(is_wanted, cleanings), None)
        if cleaning is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="custom_cleaning_not_found",
                translation_placeholders={
                    "name": name,
                    "available": ", ".join(saved.name for saved in cleanings) or "-",
                },
            )

        await self._client.async_start_custom_cleaning(cleaning)

    async def _async_update_data(self) -> tuple[CustomCleaning, ...] | None:
        """Read the list, unless the vacuum is known to be out of reach."""
        if not self._is_vacuum_answering:
            return self.data

        try:
            cleanings = await self._client.async_get_custom_cleanings()
        except XiaomiVacuumApiClientError as exception:
            is_unreachable = isinstance(
                exception, XiaomiVacuumApiClientCommunicationError
            )
            failure = UpdateFailedUnreachable if is_unreachable else UpdateFailed
            raise failure(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(exception)},
            ) from exception

        return self.data if cleanings is None else cleanings

    @property
    def _is_vacuum_answering(self) -> bool:
        state: VacuumState | None = self._state_coordinator.data

        return state is not None and self._state_coordinator.last_update_success

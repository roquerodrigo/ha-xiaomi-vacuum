"""Send a command to the vacuum on behalf of an entity or an action."""

from typing import TYPE_CHECKING

from homeassistant.exceptions import HomeAssistantError

from ..api import XiaomiVacuumApiClientError
from ..const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from .state_coordinator import XiaomiVacuumStateCoordinator


async def async_run_command(
    coordinator: XiaomiVacuumStateCoordinator, command: Awaitable[None]
) -> None:
    """
    Await a command, translating a failure of the client, and read the vacuum again.

    A command that failed or was cancelled may still have reached the vacuum, so its
    state is read in every case, once it had the time to obey.
    """
    try:
        await command
    except XiaomiVacuumApiClientError as exception:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="command_failed",
            translation_placeholders={"error": str(exception)},
        ) from exception
    finally:
        coordinator.async_schedule_read()

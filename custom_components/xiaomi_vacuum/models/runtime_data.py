"""Runtime data stored on the config entry."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from ..api import XiaomiVacuumApiClient
    from ..coordinators import (
        XiaomiVacuumCustomCleaningCoordinator,
        XiaomiVacuumMapCoordinator,
        XiaomiVacuumStateCoordinator,
    )


@dataclass(frozen=True, slots=True)
class XiaomiVacuumData:
    """What a loaded entry of a vacuum holds."""

    client: XiaomiVacuumApiClient
    coordinator: XiaomiVacuumStateCoordinator
    #: ``None`` without a Xiaomi account: the map and the fault texts come from it.
    map_coordinator: XiaomiVacuumMapCoordinator | None = None
    #: ``None`` on a model without custom cleanings.
    custom_cleaning_coordinator: XiaomiVacuumCustomCleaningCoordinator | None = None


type XiaomiVacuumConfigEntry = ConfigEntry[XiaomiVacuumData]

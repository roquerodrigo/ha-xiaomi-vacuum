"""Vacuum platform for xiaomi_vacuum."""

from __future__ import annotations

from typing import TYPE_CHECKING

import probatio
from homeassistant.core import SupportsResponse
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform

from ..spec import EntityKey
from .cleaner import XiaomiVacuum
from .start_custom_cleaning import (
    SERVICE_START_CUSTOM_CLEANING,
    START_CUSTOM_CLEANING_SCHEMA,
    async_refresh_custom_cleaning_options,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from ..data import XiaomiVacuumConfigEntry

__all__ = ["XiaomiVacuum"]

SERVICE_CLEAN_ZONE = "clean_zone"
SERVICE_REFRESH_FAULT_HISTORY = "refresh_fault_history"
SERVICE_REMOTE_CONTROL = "remote_control"

_ZONE_CORNERS = probatio.ExactSequence([probatio.Coerce(int)] * 4)

CLEAN_ZONE_SCHEMA = cv.make_entity_service_schema(
    {
        probatio.Required("zones"): probatio.All(
            cv.ensure_list,
            probatio.Length(min=1),
            [probatio.All(list, _ZONE_CORNERS, list)],
        ),
        probatio.Optional("repeats"): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1)
        ),
    }
)

REMOTE_CONTROL_SCHEMA = cv.make_entity_service_schema(
    {probatio.Required("command"): cv.string}
)

_VACUUM_CLASSES: dict[EntityKey, type[XiaomiVacuum]] = {
    EntityKey.VACUUM: XiaomiVacuum,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the vacuum entity this model advertises."""
    coordinator = entry.runtime_data.coordinator
    entities = [
        cls(coordinator=coordinator)
        for key, cls in _VACUUM_CLASSES.items()
        if key in coordinator.spec.entities
    ]
    async_add_entities(entities)
    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_CLEAN_ZONE, CLEAN_ZONE_SCHEMA, "async_clean_zone"
    )
    platform.async_register_entity_service(
        SERVICE_REMOTE_CONTROL, REMOTE_CONTROL_SCHEMA, "async_remote_control"
    )
    platform.async_register_entity_service(
        SERVICE_START_CUSTOM_CLEANING,
        START_CUSTOM_CLEANING_SCHEMA,
        "async_start_custom_cleaning",
    )
    platform.async_register_entity_service(
        SERVICE_REFRESH_FAULT_HISTORY,
        cv.make_entity_service_schema({}),
        "async_refresh_fault_history",
        supports_response=SupportsResponse.ONLY,
    )
    await async_refresh_custom_cleaning_options(hass, entry)

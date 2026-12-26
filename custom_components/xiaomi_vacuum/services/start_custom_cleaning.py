"""The ``start_custom_cleaning`` action, offering the saved cleanings as options."""

from typing import TYPE_CHECKING

import probatio
from homeassistant.components.vacuum import DOMAIN as VACUUM_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import (
    async_register_platform_entity_service,
    async_set_service_schema,
)

from ..const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ..models import CustomCleaning, XiaomiVacuumConfigEntry

_ACTION = "start_custom_cleaning"


@callback
def async_register_start_custom_cleaning(hass: HomeAssistant) -> None:
    """Register the action, which calls ``async_start_custom_cleaning``."""
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        _ACTION,
        entity_domain=VACUUM_DOMAIN,
        func="async_start_custom_cleaning",
        schema={
            probatio.Required("name"): probatio.All(cv.string, probatio.Length(min=1))
        },
    )


@callback
def async_offer_custom_cleanings(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
    cleanings: Sequence[CustomCleaning],
) -> None:
    """
    Offer the custom cleanings of every vacuum as the action's name options.

    services.yaml cannot list options that live on the device, so the
    description is replaced at runtime, the way the script integration
    describes each script's fields.
    """
    entry.runtime_data.coordinator.custom_cleanings = tuple(cleanings)
    entries = {
        loaded.entry_id: loaded
        for loaded in hass.config_entries.async_loaded_entries(DOMAIN)
    }
    entries[entry.entry_id] = entry
    names = list(
        dict.fromkeys(
            cleaning.name
            for each_entry in entries.values()
            for cleaning in each_entry.runtime_data.coordinator.custom_cleanings
        )
    )
    async_set_service_schema(
        hass,
        DOMAIN,
        _ACTION,
        {
            "fields": {
                "name": {
                    "required": True,
                    "selector": {"select": {"options": names, "custom_value": True}},
                }
            },
            "target": {"entity": {"integration": DOMAIN, "domain": VACUUM_DOMAIN}},
        },
    )

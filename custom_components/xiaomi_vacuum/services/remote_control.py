"""The ``remote_control`` action."""

import probatio
from homeassistant.components.vacuum import DOMAIN as VACUUM_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_platform_entity_service

from ..const import DOMAIN


@callback
def async_register_remote_control(hass: HomeAssistant) -> None:
    """Register the action, which calls ``async_remote_control`` of the entity."""
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        "remote_control",
        entity_domain=VACUUM_DOMAIN,
        func="async_remote_control",
        schema={probatio.Required("command"): cv.string},
    )

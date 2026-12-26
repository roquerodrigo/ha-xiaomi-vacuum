"""The ``refresh_fault_history`` action."""

from homeassistant.components.vacuum import DOMAIN as VACUUM_DOMAIN
from homeassistant.core import HomeAssistant, SupportsResponse, callback
from homeassistant.helpers.service import async_register_platform_entity_service

from ..const import DOMAIN


@callback
def async_register_refresh_fault_history(hass: HomeAssistant) -> None:
    """Register the action, answered by ``async_refresh_fault_history``."""
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        "refresh_fault_history",
        entity_domain=VACUUM_DOMAIN,
        func="async_refresh_fault_history",
        schema={},
        supports_response=SupportsResponse.ONLY,
    )

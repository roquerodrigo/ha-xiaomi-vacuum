"""Xiaomi Vacuum integration for Home Assistant."""

from functools import partial
from typing import TYPE_CHECKING, cast

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv

from .account import (
    async_store_cloud_device,
    async_store_cloud_session,
    stored_cloud_device,
    stored_cloud_session,
)
from .api import XiaomiVacuumApiClient, XiaomiVacuumApiClientCommunicationError
from .cloud import XiaomiCloud, XiaomiCloudConnectionError, XiaomiCloudError
from .const import DOMAIN, LOGGER
from .coordinators import XiaomiVacuumMapCoordinator, XiaomiVacuumStateCoordinator
from .identity import async_store_device_info, stored_device_info
from .issues import (
    async_create_cannot_connect_issue,
    async_create_unsupported_model_issue,
    async_delete_cannot_connect_issue,
    async_delete_unsupported_model_issue,
)
from .models import XiaomiVacuumData
from .services import (
    async_register_clean_zone,
    async_register_refresh_fault_history,
    async_register_remote_control,
    async_register_start_custom_cleaning,
)
from .spec import DEFAULT_MODEL, SUPPORTED_MODELS, get_spec
from .storage import XiaomiVacuumMapStore

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .models import XiaomiVacuumConfigData, XiaomiVacuumConfigEntry

PLATFORMS: tuple[Platform, ...] = (
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.IMAGE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.VACUUM,
)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(
    hass: HomeAssistant,
    config: ConfigType,  # noqa: ARG001 -- part of the signature Home Assistant calls
) -> bool:
    """Register the actions, which outlive any single config entry."""
    async_register_clean_zone(hass)
    async_register_refresh_fault_history(hass)
    async_register_remote_control(hass)
    async_register_start_custom_cleaning(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
) -> bool:
    """Set up Xiaomi Vacuum from a config entry."""
    config = cast("XiaomiVacuumConfigData", entry.data)
    stored_info = stored_device_info(config)
    probe = XiaomiVacuumApiClient(
        config["host"],
        config["token"],
        get_spec(stored_info.model if stored_info else DEFAULT_MODEL),
    )
    is_offline = False
    try:
        try:
            info = await probe.async_get_info()
        finally:
            await probe.async_close()
    except XiaomiVacuumApiClientCommunicationError as exception:
        if stored_info is None:
            # First setup ever: there is nothing to create the entities from.
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(exception)},
            ) from exception
        LOGGER.warning(
            "Vacuum unreachable at setup; continuing with cached device info: %s",
            exception,
        )
        info = stored_info
        is_offline = True
    else:
        async_store_device_info(hass, entry, info)
    if info.model and info.model not in SUPPORTED_MODELS:
        async_create_unsupported_model_issue(hass, entry, info.model)
    else:
        async_delete_unsupported_model_issue(hass, entry)

    cloud = await _async_connect_cloud(hass, entry)
    spec = get_spec(info.model)
    client = XiaomiVacuumApiClient(config["host"], config["token"], spec, cloud)
    entry.async_on_unload(client.async_close)
    coordinator = XiaomiVacuumStateCoordinator(
        hass, entry, client=client, spec=spec, device_info=info, cloud=cloud
    )
    map_coordinator = None
    if cloud is not None:
        map_coordinator = XiaomiVacuumMapCoordinator(
            hass,
            entry,
            cloud=cloud,
            state_coordinator=coordinator,
            store=XiaomiVacuumMapStore(hass, entry.entry_id),
        )
    entry.runtime_data = XiaomiVacuumData(
        client=client, coordinator=coordinator, map_coordinator=map_coordinator
    )
    if is_offline:
        async_create_cannot_connect_issue(hass, entry)
        # Tolerant refresh: entities are created and marked unavailable by the
        # coordinator instead of holding the whole entry in SETUP_RETRY.
        await coordinator.async_refresh()
    else:
        await coordinator.async_config_entry_first_refresh()
    if map_coordinator is not None:
        await map_coordinator.async_load_stored()
        entry.async_on_unload(
            coordinator.async_add_listener(map_coordinator.async_follow_cleaning_job)
        )
        entry.async_create_background_task(
            hass, map_coordinator.async_refresh(), f"{DOMAIN}_map_first_refresh"
        )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_connect_cloud(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> XiaomiCloud | None:
    """
    Resume the session of the account and find the vacuum in it.

    A vacuum found on an earlier setup is used straight away and checked in the
    background, so the setup does not wait for the lookup.
    """
    config = cast("XiaomiVacuumConfigData", entry.data)
    country = config.get("cloud_country")
    tokens = stored_cloud_session(config)
    if not country or tokens is None:
        return None
    cloud = XiaomiCloud(
        hass,
        country,
        tokens,
        on_session_refreshed=partial(async_store_cloud_session, hass, entry),
    )
    entry.async_on_unload(cloud.async_close)
    if (device := stored_cloud_device(config)) is not None:
        cloud.adopt_device(device)
        entry.async_create_background_task(
            hass,
            _async_revalidate_cloud_device(hass, entry, cloud),
            f"{DOMAIN}_revalidate_cloud_device",
        )
        return cloud
    try:
        device = await cloud.async_resolve_device(config["token"])
    except XiaomiCloudConnectionError as exception:
        # Transient network failure (e.g. DNS not up yet while the host
        # boots): retry the whole entry instead of treating it as an
        # expired session.
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="map_update_failed",
            translation_placeholders={"error": str(exception)},
        ) from exception
    except XiaomiCloudError as exception:
        LOGGER.warning(
            "Cloud session invalid; starting reauth to refresh: %s", exception
        )
        entry.async_start_reauth(hass)
        return None
    async_store_cloud_device(hass, entry, device)
    return cloud


async def _async_revalidate_cloud_device(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry, cloud: XiaomiCloud
) -> None:
    """Confirm the reused cloud device and session, prompting reauth if rejected."""
    try:
        device = await cloud.async_resolve_device(entry.data["token"])
    except XiaomiCloudConnectionError as exception:
        LOGGER.debug("Cloud device check skipped, cloud unreachable: %s", exception)
        return
    except XiaomiCloudError as exception:
        LOGGER.warning(
            "Cloud session invalid; starting reauth to refresh: %s", exception
        )
        entry.async_start_reauth(hass)
        return
    async_store_cloud_device(hass, entry, device)


async def async_unload_entry(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
) -> None:
    """Withdraw what the entry told the user."""
    async_delete_cannot_connect_issue(hass, entry)
    async_delete_unsupported_model_issue(hass, entry)

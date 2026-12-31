"""Xiaomi Vacuum integration for Home Assistant."""

from functools import partial
from typing import TYPE_CHECKING, cast

from homeassistant.const import Platform
from homeassistant.helpers import config_validation as cv

from .account import VacuumLookup, async_create_cloud
from .api import XiaomiVacuumApiClient
from .const import DOMAIN
from .coordinators import (
    XiaomiVacuumCustomCleaningCoordinator,
    XiaomiVacuumMapCoordinator,
    XiaomiVacuumStateCoordinator,
)
from .identity import async_identify, stored_device_info
from .issues import (
    async_create_unsupported_model_issue,
    async_delete_cannot_connect_issue,
    async_delete_unsupported_model_issue,
    async_delete_vacuum_not_in_account_issue,
    async_delete_vacuum_paired_again_issue,
)
from .models import XiaomiVacuumData
from .services import (
    async_offer_custom_cleanings,
    async_register_clean_zone,
    async_register_refresh_fault_history,
    async_register_remote_control,
    async_register_start_custom_cleaning,
)
from .spec import SUPPORTED_MODELS, Property, get_spec
from .storage import XiaomiVacuumMapStore

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .models import (
        XiaomiVacuumConfigData,
        XiaomiVacuumConfigEntry,
    )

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
    """
    Set up a vacuum from its config entry.

    After the first time it waits for nobody: a vacuum that does not answer has its
    entities from its last identity, and what comes from the cloud arrives later.
    """
    config = cast("XiaomiVacuumConfigData", entry.data)
    device_info = stored_device_info(config)
    is_identified = device_info is None
    if device_info is None:
        device_info = await async_identify(hass, entry)

    if device_info.model and device_info.model not in SUPPORTED_MODELS:
        async_create_unsupported_model_issue(hass, entry, device_info.model)
    else:
        async_delete_unsupported_model_issue(hass, entry)

    spec = get_spec(device_info.model)
    cloud = async_create_cloud(hass, entry)
    if cloud is not None:
        entry.async_on_unload(cloud.async_close)

    client = XiaomiVacuumApiClient(config["host"], config["token"], spec, cloud)
    entry.async_on_unload(client.async_close)
    coordinator = XiaomiVacuumStateCoordinator(
        hass,
        entry,
        client=client,
        spec=spec,
        device_info=device_info,
        is_identified=is_identified,
        cloud=cloud,
    )
    map_coordinator = None
    if cloud is not None:
        map_store = XiaomiVacuumMapStore(hass, entry.entry_id)
        entry.async_on_unload(map_store.async_flush)
        map_coordinator = XiaomiVacuumMapCoordinator(
            hass,
            entry,
            cloud=cloud,
            state_coordinator=coordinator,
            store=map_store,
        )
        await map_coordinator.async_load_stored()

    custom_cleaning_coordinator = None
    if Property.USER_DEFINE_SWEEP_CONFIG in spec.property_mapping:
        custom_cleaning_coordinator = XiaomiVacuumCustomCleaningCoordinator(
            hass, entry, client=client, state_coordinator=coordinator
        )

    entry.runtime_data = XiaomiVacuumData(
        client=client,
        coordinator=coordinator,
        map_coordinator=map_coordinator,
        custom_cleaning_coordinator=custom_cleaning_coordinator,
    )
    await coordinator.async_start()
    if cloud is not None and map_coordinator is not None:
        entry.async_on_unload(
            coordinator.async_add_listener(map_coordinator.async_follow_cleaning_job)
        )
        entry.async_create_background_task(
            hass, map_coordinator.async_refresh(), f"{DOMAIN}_map_first_refresh"
        )
        VacuumLookup(hass, entry, cloud, map_coordinator).async_start()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if custom_cleaning_coordinator is not None:
        entry.async_on_unload(
            custom_cleaning_coordinator.async_add_listener(
                partial(async_offer_custom_cleanings, hass, entry)
            )
        )
        entry.async_on_unload(
            coordinator.async_add_listener(
                custom_cleaning_coordinator.async_follow_vacuum
            )
        )
        custom_cleaning_coordinator.async_follow_vacuum()

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
) -> bool:
    """
    Unload a config entry, waiting for a session that is being renewed.

    Home Assistant waits for this without a limit, unlike for what
    ``async_on_unload`` returns, so a reload starts with the session that is stored.
    """
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False

    if (cloud := entry.runtime_data.coordinator.cloud) is not None:
        await cloud.async_close()

    return True


async def async_remove_entry(
    hass: HomeAssistant,
    entry: XiaomiVacuumConfigEntry,
) -> None:
    """Withdraw what the entry told the user and delete what it stored."""
    async_delete_cannot_connect_issue(hass, entry)
    async_delete_unsupported_model_issue(hass, entry)
    async_delete_vacuum_not_in_account_issue(hass, entry)
    async_delete_vacuum_paired_again_issue(hass, entry)
    await XiaomiVacuumMapStore(hass, entry.entry_id).async_remove()

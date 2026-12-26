"""Setup, unload and removal of an entry."""

import errno

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from xiaomi_vacuum_sdk import MiotConnectionError, MiotDeviceError

from custom_components.xiaomi_vacuum.const import DOMAIN

from .conftest import b64_name, build_dreame_map
from .installation import ENTRY_ID, installed_entry
from .vacuum_device import FakeVacuum, connected
from .xiaomi_cloud import FakeXiaomiCloud, online

OFFLINE = MiotConnectionError("no response")
#: What the library lets through before the network is up.
NO_NETWORK = OSError(errno.ENETUNREACH, "Network is unreachable")


@pytest.fixture
def vacuum() -> FakeVacuum:
    return FakeVacuum("xiaomi.vacuum.c102gl")


@pytest.fixture
def cloud(vacuum) -> FakeXiaomiCloud:
    cloud = FakeXiaomiCloud(vacuum)
    cloud.map_blob = build_dreame_map({"1": {"name": b64_name("Living room")}})
    return cloud


@pytest.fixture
async def start(hass, vacuum, cloud):
    """Set up an entry and wait for everything it does."""

    async def set_up(entry):
        entry.add_to_hass(hass)
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        return entry

    with connected(vacuum), online(cloud):
        yield set_up
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            await hass.config_entries.async_unload(entry.entry_id)


def _issue(hass, name: str):
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{name}_{ENTRY_ID}")


async def test_an_entry_loads_unloads_and_loads_again(hass, start, vacuum):
    entry = await start(installed_entry(vacuum))
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("vacuum.x20_plus").state == "docked"

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get("vacuum.x20_plus").state == "unavailable"

    assert await hass.config_entries.async_setup(entry.entry_id)
    assert hass.states.get("vacuum.x20_plus").state == "docked"


@pytest.mark.parametrize("failure", [OFFLINE, NO_NETWORK], ids=["offline", "network"])
async def test_the_first_setup_waits_for_the_vacuum(hass, start, vacuum, failure):
    """There is nothing to create the entities from until it answers."""
    vacuum.failures[None] = failure
    entry = await start(installed_entry(vacuum, without=("device_info",)))
    assert entry.state is ConfigEntryState.SETUP_RETRY

    vacuum.failures.clear()
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data["device_info"] == {
        "model": "xiaomi.vacuum.c102gl",
        "mac_address": vacuum.mac,
        "firmware_version": "1.0.0",
        "hardware_version": "rev1",
    }


@pytest.mark.parametrize("failure", [OFFLINE, NO_NETWORK], ids=["offline", "network"])
async def test_a_vacuum_that_is_off_has_its_entities(hass, start, vacuum, failure):
    vacuum.failures[None] = failure
    entry = await start(installed_entry(vacuum))
    assert entry.state is ConfigEntryState.LOADED
    for entity_id in (
        "vacuum.x20_plus",
        "binary_sensor.x20_plus_cleaning_in_progress",
        "sensor.x20_plus_battery",
    ):
        assert hass.states.get(entity_id).state == "unavailable"
    issue = _issue(hass, "cannot_connect")
    assert issue.translation_placeholders == {"name": "X20 Plus", "host": vacuum.host}

    vacuum.failures.clear()
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("vacuum.x20_plus").state == "docked"
    assert _issue(hass, "cannot_connect") is None


async def test_an_unknown_model_works_and_is_an_issue(hass, start, vacuum):
    vacuum.model = "xiaomi.vacuum.unknown"
    entry = await start(installed_entry(vacuum, without=("device_info",)))
    assert entry.state is ConfigEntryState.LOADED
    issue = _issue(hass, "unsupported_model")
    assert issue.translation_placeholders["model"] == "xiaomi.vacuum.unknown"


async def test_removing_an_entry_withdraws_its_issues(hass, start, vacuum):
    vacuum.model = "xiaomi.vacuum.unknown"
    vacuum.failures["get_properties"] = OFFLINE
    entry = await start(installed_entry(vacuum))
    assert _issue(hass, "cannot_connect")
    assert _issue(hass, "unsupported_model")
    await hass.config_entries.async_remove(entry.entry_id)
    assert _issue(hass, "cannot_connect") is None
    assert _issue(hass, "unsupported_model") is None


async def test_the_vacuum_of_the_account_is_stored(start, vacuum):
    entry = await start(installed_entry(vacuum, without=("cloud_device",)))
    assert entry.data["cloud_device"] == {
        "device_id": vacuum.device_id,
        "name": "X20 Plus",
        "model": "xiaomi.vacuum.c102gl",
        "country": "de",
        "local_ip": vacuum.host,
        "mac": vacuum.mac,
    }


async def test_the_vacuum_stored_for_another_region_is_looked_up_again(start, vacuum):
    entry = installed_entry(vacuum)
    stored = {**entry.data["cloud_device"], "country": "us", "device_id": "other"}
    entry = await start(installed_entry(vacuum, cloud_device=stored))
    assert entry.data["cloud_device"]["device_id"] == vacuum.device_id
    assert entry.data["cloud_device"]["country"] == "de"


async def test_a_vacuum_renamed_in_the_account_is_stored_again(start, vacuum):
    entry = installed_entry(vacuum)
    stored = {**entry.data["cloud_device"], "name": "Old name"}
    entry = await start(installed_entry(vacuum, cloud_device=stored))
    assert entry.data["cloud_device"]["name"] == "X20 Plus"


async def test_the_map_arrives_after_the_setup(hass, start, vacuum):
    from homeassistant.components.image import async_get_image

    await start(installed_entry(vacuum))
    image = await async_get_image(hass, "image.x20_plus_map")
    assert image.content.startswith(b"\x89PNG")


async def test_the_map_follows_the_cleaning_job(hass, start, vacuum, cloud):
    entry = await start(installed_entry(vacuum))
    downloads = cloud.requests["map_download"]
    vacuum.state |= {"status": 12, "task_status": 1}
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert cloud.requests["map_download"] == downloads + 1
    map_coordinator = entry.runtime_data.map_coordinator
    assert map_coordinator.update_interval.total_seconds() == 20


async def test_a_reload_leaves_no_connection_behind(hass, start, vacuum, cloud):
    entry = await start(installed_entry(vacuum))
    assert len(vacuum.open_endpoints) == 1
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(vacuum.open_endpoints) == 1
    await hass.config_entries.async_unload(entry.entry_id)
    assert not vacuum.open_endpoints
    assert not cloud.open_sessions


@pytest.mark.parametrize("without", [(), ("device_info",)])
async def test_a_setup_that_fails_leaves_no_connection_behind(
    hass, start, vacuum, cloud, without
):
    vacuum.failures["get_properties"] = OFFLINE
    entry = await start(installed_entry(vacuum, without=without))
    await hass.config_entries.async_unload(entry.entry_id)
    assert not vacuum.open_endpoints
    assert not cloud.open_sessions


async def test_a_vacuum_that_answers_with_an_error_is_not_offline(hass, start, vacuum):
    """It is busy (-30001) or did not get what it was asked, but it is there."""
    vacuum.failures[None] = MiotDeviceError("get_properties", -30001, "busy")
    entry = await start(installed_entry(vacuum))
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("vacuum.x20_plus").state == "unavailable"
    assert _issue(hass, "cannot_connect") is None


async def test_the_first_setup_waits_for_a_vacuum_that_is_busy(start, vacuum):
    vacuum.failures[None] = MiotDeviceError("miIO.info", -30001, "busy")
    entry = await start(installed_entry(vacuum, without=("device_info",)))
    assert entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.parametrize("without", [(), ("cloud_device",)])
async def test_a_vacuum_out_of_the_account_is_an_issue_and_not_a_lost_session(
    hass, start, vacuum, cloud, without
):
    cloud.vacuums = []
    entry = await start(installed_entry(vacuum, without=without))
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("vacuum.x20_plus").state == "docked"
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    issue = _issue(hass, "vacuum_not_in_account")
    assert issue.translation_placeholders == {"name": "X20 Plus"}

    cloud.vacuums = [vacuum]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _issue(hass, "vacuum_not_in_account") is None


async def test_removing_an_entry_withdraws_the_issue_of_its_account(
    hass, start, vacuum, cloud
):
    cloud.vacuums = []
    entry = await start(installed_entry(vacuum))
    await hass.config_entries.async_remove(entry.entry_id)
    assert _issue(hass, "vacuum_not_in_account") is None

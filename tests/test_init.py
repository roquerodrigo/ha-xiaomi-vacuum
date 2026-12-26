"""Setup, unload and removal of an entry."""

import asyncio
import errno
import threading
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import async_capture_events, async_fire_time_changed
from xiaomi_vacuum_sdk import MiotConnectionError, MiotDeviceError
from xiaomi_vacuum_sdk.miot.transport import MiotTransport

from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.coordinators import (
    XiaomiVacuumStateCoordinator,
    state_coordinator,
)

from .conftest import b64_name, build_dreame_map
from .installation import ENTRY_ID, MAP_KEY, installed_entry
from .vacuum_device import FakeVacuum, connected
from .xiaomi_cloud import FakeXiaomiCloud, RequestGate, fault_message, online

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


async def test_a_vacuum_that_is_off_does_not_hold_the_start(hass, vacuum, cloud):
    """The library gives up after most of a minute."""
    gave_up = asyncio.Event()

    async def wait_for_an_answer(_self, _method, _params):
        await gave_up.wait()
        raise OFFLINE

    entry = installed_entry(vacuum)
    entry.add_to_hass(hass)
    with (
        patch.object(state_coordinator, "_FIRST_POLL_PATIENCE_SECONDS", 0.05),
        connected(vacuum),
        patch.object(MiotTransport, "request", wait_for_an_answer),
        online(cloud),
    ):
        async with asyncio.timeout(5):
            assert await hass.config_entries.async_setup(entry.entry_id)
        assert hass.states.get("vacuum.x20_plus").state == "unavailable"
        assert _issue(hass, "cannot_connect") is None
        gave_up.set()
        await hass.async_block_till_done(wait_background_tasks=True)
        assert hass.states.get("vacuum.x20_plus").state == "unavailable"
        assert _issue(hass, "cannot_connect")
        await hass.config_entries.async_unload(entry.entry_id)


def test_the_first_poll_is_given_up_before_home_assistant_complains():
    """It warns about a setup that takes more than ten seconds."""
    assert state_coordinator._FIRST_POLL_PATIENCE_SECONDS == 5


async def test_a_vacuum_that_answers_is_never_unavailable_at_the_start(
    hass, start, vacuum
):
    changes = async_capture_events(hass, "state_changed")
    await start(installed_entry(vacuum))
    states = [
        change.data["new_state"].state
        for change in changes
        if change.data["entity_id"] == "vacuum.x20_plus"
    ]
    assert states[0] == "docked"
    assert "unavailable" not in states


class _SilentCloud(FakeXiaomiCloud):
    """A cloud that keeps every request waiting, as a bad connection does."""

    def __init__(self, *vacuums) -> None:
        super().__init__(*vacuums)
        self.is_over = threading.Event()

    def answer(self, url, **kwargs):
        self.is_over.wait(20)
        return super().answer(url, **kwargs)


@pytest.mark.parametrize("without", [(), ("cloud_device",)])
async def test_the_vacuum_does_not_wait_for_the_cloud(hass, vacuum, without):
    cloud = _SilentCloud(vacuum)
    cloud.messages = [fault_message(68, "Mop pads need to be rinsed")]
    entry = installed_entry(vacuum, without=without)
    entry.add_to_hass(hass)
    with connected(vacuum), online(cloud):
        try:
            async with asyncio.timeout(5):
                assert await hass.config_entries.async_setup(entry.entry_id)
                assert hass.states.get("vacuum.x20_plus").state == "docked"
                # There is no text to wait for until the vacuum of the account is
                # known.
                error = "Error 68" if without else "unavailable"
                assert hass.states.get("sensor.x20_plus_error").state == error
                vacuum.state["battery_level"] = 42
                await entry.runtime_data.coordinator.async_refresh()
                assert hass.states.get("sensor.x20_plus_battery").state == "42"
        finally:
            cloud.is_over.set()
        await hass.async_block_till_done(wait_background_tasks=True)
        if not without:
            assert (
                hass.states.get("sensor.x20_plus_error").state
                == "Mop pads need to be rinsed"
            )
        await hass.config_entries.async_unload(entry.entry_id)


async def test_the_text_of_a_fault_does_not_postpone_the_polls(
    hass, start, vacuum, cloud
):
    cloud.messages = [fault_message(69, "Mop pads need to be rinsed")]
    entry = await start(installed_entry(vacuum))
    coordinator = entry.runtime_data.coordinator
    gate = RequestGate(cloud, "messages")
    vacuum.raise_fault(69)
    await coordinator.async_refresh()
    with patch.object(coordinator, "_schedule_refresh") as schedule:
        gate.open()
        await hass.async_block_till_done(wait_background_tasks=True)
    schedule.assert_not_called()
    assert hass.states.get("sensor.x20_plus_error").state.startswith("Mop pads")


async def test_a_vacuum_never_found_is_looked_up_until_the_cloud_answers(
    hass, start, vacuum, cloud, freezer
):
    cloud.failures["homes"] = 500
    entry = await start(installed_entry(vacuum, without=("cloud_device",)))
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("image.x20_plus_map").state == "unavailable"
    cloud.failures.clear()
    freezer.tick(61)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data["cloud_device"]["device_id"] == vacuum.device_id
    assert hass.states.get("image.x20_plus_map").state != "unavailable"


async def test_nothing_is_left_to_happen_after_the_unload(hass, start, vacuum):
    entry = await start(installed_entry(vacuum))
    coordinator = entry.runtime_data.coordinator
    coordinator.async_schedule_read()
    await hass.config_entries.async_unload(entry.entry_id)
    assert not coordinator._listeners
    assert coordinator._cancel_read is None
    # Such as for a command that ends later than the entry.
    coordinator.async_schedule_read()
    assert coordinator._cancel_read is None


async def test_a_new_firmware_reaches_the_device(hass, start, vacuum):
    entry = installed_entry(vacuum)
    vacuum.firmware = "2.0.0"
    entry = await start(entry)
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, ENTRY_ID), ENTRY_ID
    )
    assert device.sw_version == "2.0.0"
    assert entry.data["device_info"]["firmware_version"] == "2.0.0"


async def test_a_vacuum_of_another_model_loads_with_its_own_entities(
    hass, start, vacuum
):
    """What was stored came from the default of a release that did not know it."""
    stored = {**installed_entry(vacuum).data["device_info"]}
    stored["model"] = "xiaomi.vacuum.b108gl"
    entry = await start(installed_entry(vacuum, device_info=stored))
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.coordinator.spec.model == vacuum.model
    assert hass.states.get("vacuum.x20_plus").state == "docked"


async def test_the_map_of_an_entry_is_kept_and_leaves_with_it(
    hass, start, vacuum, hass_storage
):
    entry = await start(installed_entry(vacuum))
    assert MAP_KEY not in hass_storage
    await hass.config_entries.async_unload(entry.entry_id)
    assert hass_storage[MAP_KEY]["data"]["rooms"] == [
        {"id": "1", "name": "Living room"}
    ]

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert MAP_KEY not in hass_storage


async def test_what_the_entry_learns_does_not_load_it_again(hass, start, vacuum, cloud):
    """A new session, the vacuum of the account and a firmware are all stored."""
    cloud.expire_service_token()
    vacuum.firmware = "1.0.0"
    entry = installed_entry(vacuum, without=("cloud_device",))
    vacuum.firmware = "2.0.0"
    with patch.object(
        hass.config_entries, "async_reload", wraps=hass.config_entries.async_reload
    ) as reload:
        entry = await start(entry)
    assert entry.data["cloud_service_token"] == cloud.service_token
    assert entry.data["cloud_device"]["device_id"] == vacuum.device_id
    assert entry.data["device_info"]["firmware_version"] == "2.0.0"
    reload.assert_not_called()
    assert not entry.update_listeners
    assert cloud.sign_ins == 1


async def test_a_new_sign_in_loads_the_entry_once(hass, start, vacuum, cloud):
    entry = await start(installed_entry(vacuum))
    coordinators = []
    init = XiaomiVacuumStateCoordinator.__init__

    def count(self, *args, **kwargs):
        coordinators.append(self)
        init(self, *args, **kwargs)

    with patch.object(XiaomiVacuumStateCoordinator, "__init__", count):
        flow = await entry.start_reauth_flow(hass)
        flow = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
        await hass.async_block_till_done()
        flow = await hass.config_entries.flow.async_configure(flow["flow_id"])
        await hass.async_block_till_done(wait_background_tasks=True)
    assert flow["reason"] == "reauth_successful"
    assert len(coordinators) == 1


async def test_a_reload_waits_for_a_session_that_is_being_renewed(
    hass, start, vacuum, cloud
):
    """Or it would start with a login already spent, and ask for a QR code."""
    entry = await start(installed_entry(vacuum))
    cloud.expire_service_token()
    gate = RequestGate(cloud, "sign_in")
    poll = hass.async_create_task(entry.runtime_data.map_coordinator.async_refresh())
    await gate.wait(hass)
    reload = hass.async_create_task(hass.config_entries.async_reload(entry.entry_id))
    await asyncio.sleep(0.05)
    assert not reload.done()
    gate.open()
    await reload
    await poll
    await hass.async_block_till_done(wait_background_tasks=True)
    assert cloud.sign_ins == 1
    assert entry.data["cloud_pass_token"] == cloud.pass_token
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)


async def test_the_unload_itself_waits_for_the_renewal(hass, start, vacuum, cloud):
    """What Home Assistant does afterwards is given up after ten seconds."""
    entry = await start(installed_entry(vacuum))
    cloud.expire_service_token()
    gate = RequestGate(cloud, "sign_in")
    poll = hass.async_create_background_task(
        entry.runtime_data.map_coordinator.async_refresh(), "poll"
    )
    await gate.wait(hass)
    stored = []
    process_on_unload = ConfigEntry._async_process_on_unload

    async def note_what_is_stored(self, hass):
        stored.append(self.data["cloud_pass_token"])
        await process_on_unload(self, hass)

    with patch.object(ConfigEntry, "_async_process_on_unload", note_what_is_stored):
        unload = hass.async_create_task(
            hass.config_entries.async_unload(entry.entry_id)
        )
        await asyncio.sleep(0.05)
        gate.open()
        await unload
    await poll
    assert stored == [cloud.pass_token]

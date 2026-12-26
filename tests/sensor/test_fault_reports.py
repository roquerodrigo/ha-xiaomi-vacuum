"""What the fault sensors tell while the account is asked for the text of a fault."""

import asyncio
import json

import pytest
from pytest_homeassistant.common import async_capture_events

from tests.installation import installed_entry
from tests.vacuum_device import FakeVacuum, connected
from tests.xiaomi_cloud import FakeXiaomiCloud, RequestGate, fault_message, online

CODE = 210009
TEXT = "The robot could not return to the dock"
SENSORS = (
    "sensor.vacuum_error",
    "sensor.vacuum_error_code",
    "sensor.vacuum_last_fault",
)


@pytest.fixture
def vacuum() -> FakeVacuum:
    return FakeVacuum("xiaomi.vacuum.d109gl")


@pytest.fixture
def cloud(vacuum) -> FakeXiaomiCloud:
    return FakeXiaomiCloud(vacuum)


@pytest.fixture
async def entry(hass, vacuum, cloud):
    """An entry that has not been set up yet."""
    entry = installed_entry(vacuum)
    entry.add_to_hass(hass)
    with connected(vacuum), online(cloud):
        yield entry
        await hass.config_entries.async_unload(entry.entry_id)


@pytest.fixture
async def coordinator(hass, entry):
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry.runtime_data.coordinator


@pytest.fixture
def changes(hass, coordinator):
    """The events of each entity since it was set up."""
    events = async_capture_events(hass, "state_changed")

    def of(entity_id):
        return [
            event.data["new_state"].state
            for event in events
            if event.data["entity_id"] == entity_id
        ]

    return of


async def _poll(hass, coordinator):
    """Start a poll, which may be waiting for the cloud when this returns."""
    return hass.async_create_task(coordinator.async_refresh())


@pytest.mark.parametrize(
    ("messages", "failure", "state"),
    [
        ([fault_message(CODE, TEXT)], None, TEXT),
        ([], None, f"Error {CODE}"),
        ([], 502, f"Error {CODE}"),
    ],
    ids=["with a text", "without a text", "with a cloud in trouble"],
)
async def test_a_new_fault_changes_each_entity_once(
    hass, coordinator, vacuum, cloud, changes, messages, failure, state
):
    cloud.messages = messages
    cloud.failures["messages"] = failure
    gate = RequestGate(cloud, "messages")
    vacuum.raise_fault(CODE)
    poll = await _poll(hass, coordinator)
    await gate.wait(hass)
    await asyncio.sleep(0.05)
    assert [changes(sensor) for sensor in SENSORS] == [[], [], []]
    assert hass.states.get("sensor.vacuum_error").state == "OK"

    gate.open()
    await poll
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [changes(sensor) for sensor in SENSORS] == [
        [state],
        [str(CODE)],
        [str(CODE)],
    ]
    assert changes("vacuum.vacuum") == ["error"]
    error = hass.states.get("sensor.vacuum_error_code")
    assert error.attributes["fault_text"] == (state if messages else None)
    assert error.attributes["raw_fault_codes"] == [CODE]


async def test_the_other_entities_do_not_wait_for_the_text(
    hass, coordinator, vacuum, cloud
):
    gate = RequestGate(cloud, "messages")
    vacuum.raise_fault(CODE)
    vacuum.state["battery_level"] = 42
    poll = await _poll(hass, coordinator)
    await gate.wait(hass)
    async with asyncio.timeout(1):
        await poll
    assert hass.states.get("sensor.vacuum_battery").state == "42"
    assert hass.states.get("vacuum.vacuum").state == "error"
    vacuum.state["battery_level"] = 41
    async with asyncio.timeout(1):
        await coordinator.async_refresh()
    assert hass.states.get("sensor.vacuum_battery").state == "41"
    gate.open()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert cloud.requests["messages"] == 1


async def test_a_fault_that_is_active_at_the_start_is_told_once(
    hass, entry, vacuum, cloud
):
    events = async_capture_events(hass, "state_changed")
    cloud.messages = [fault_message(CODE, TEXT)]
    vacuum.raise_fault(CODE)
    gate = RequestGate(cloud, "messages")
    setup = hass.async_create_task(hass.config_entries.async_setup(entry.entry_id))
    await gate.wait(hass)
    await asyncio.sleep(0.05)
    gate.open()
    await setup
    await hass.async_block_till_done(wait_background_tasks=True)
    states = {
        sensor: [
            event.data["new_state"].state
            for event in events
            if event.data["entity_id"] == sensor
            and event.data["new_state"].state != "unavailable"
        ]
        for sensor in SENSORS
    }
    assert list(states.values()) == [[TEXT], [str(CODE)], [str(CODE)]]


async def test_a_fault_shorter_than_its_lookup_is_told(
    hass, coordinator, vacuum, cloud, changes
):
    cloud.messages = [fault_message(CODE, TEXT)]
    gate = RequestGate(cloud, "messages")
    vacuum.raise_fault(CODE)
    await coordinator.async_refresh()
    vacuum.raise_fault(0)
    await coordinator.async_refresh()
    assert changes("sensor.vacuum_error") == []
    gate.open()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert changes("sensor.vacuum_error") == [TEXT]
    await coordinator.async_refresh()
    assert changes("sensor.vacuum_error") == [TEXT, "OK"]


async def test_a_fault_raised_during_the_lookup_of_another_is_told_too(
    hass, coordinator, vacuum, cloud, changes
):
    cloud.messages = [fault_message(CODE, TEXT)]
    gate = RequestGate(cloud, "messages")
    vacuum.raise_fault(CODE)
    await coordinator.async_refresh()
    vacuum.raise_fault(210017)
    await coordinator.async_refresh()
    gate.open()
    await hass.async_block_till_done(wait_background_tasks=True)
    await coordinator.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert changes("sensor.vacuum_error") == [TEXT, "Error 210017"]


async def test_a_fault_raised_while_a_text_is_looked_for_again(
    hass, coordinator, vacuum, cloud, changes, freezer
):
    """The text of an older fault may be on its way when a new one is raised."""
    vacuum.raise_fault(CODE)
    await coordinator.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    freezer.tick(61)
    gate = RequestGate(cloud, "messages")
    await coordinator.async_refresh()
    await gate.wait(hass)
    vacuum.raise_fault(210017)
    await coordinator.async_refresh()
    assert changes("sensor.vacuum_error") == [f"Error {CODE}"]
    gate.open()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert changes("sensor.vacuum_error") == [f"Error {CODE}", "Error 210017"]
    assert cloud.requests["messages"] == 3


async def test_a_lookup_that_breaks_does_not_hide_the_fault(
    hass, coordinator, vacuum, cloud, changes
):
    cloud.failures["messages"] = RuntimeError("nobody expects this")
    vacuum.raise_fault(CODE)
    await coordinator.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert changes("sensor.vacuum_error") == [f"Error {CODE}"]


def test_the_faults_are_reported_as_the_vacuum_does(vacuum):
    vacuum.raise_fault(CODE)
    assert json.loads(vacuum.state["fault_ids"])["fault"] == [CODE]

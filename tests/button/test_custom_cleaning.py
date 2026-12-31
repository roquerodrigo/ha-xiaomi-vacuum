"""The buttons of the custom cleanings saved in the Mi Home app."""

import json

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import async_fire_time_changed
from xiaomi_vacuum_sdk import MiotConnectionError

from tests.installation import ENTRY_ID, installed_entry
from tests.vacuum_device import FakeVacuum, connected

QUICK = "button.vacuum_quick_cleaning"
HALLWAY = "button.vacuum_hallway"
FIVE_MINUTES = 301


def _config(**cleanings: int) -> str:
    """Return the list as the vacuum publishes it, from each name to its id."""
    return json.dumps(
        {
            "user_labels": [
                {"id": identifier, "name": name.replace("_", " ")}
                for name, identifier in cleanings.items()
            ]
        }
    )


@pytest.fixture
def vacuum(request) -> FakeVacuum:
    vacuum = FakeVacuum(getattr(request, "param", "xiaomi.vacuum.d109gl"))
    vacuum.state["config"] = _config(Quick_cleaning=1001, Hallway=1002)

    return vacuum


@pytest.fixture
async def set_up(hass, vacuum):
    entry = installed_entry(vacuum, without=("cloud_ssecurity",))
    entry.add_to_hass(hass)

    async def set_up():
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)

        return entry

    with connected(vacuum):
        yield set_up
        await hass.config_entries.async_unload(entry.entry_id)


@pytest.fixture
def wait(hass, freezer):
    async def wait(seconds: float) -> None:
        freezer.tick(seconds)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    return wait


def _buttons(hass) -> dict[str, str]:
    """Return the unique id of each custom cleaning button of the registry."""
    prefix = f"{ENTRY_ID}_custom_cleaning_"

    return {
        entry.entity_id: entry.unique_id.removeprefix(prefix)
        for entry in er.async_entries_for_config_entry(er.async_get(hass), ENTRY_ID)
        if entry.unique_id.startswith(prefix)
    }


def _config_reads(vacuum: FakeVacuum) -> int:
    return sum(poll[0]["did"] == "config" for poll in vacuum.polls())


async def _press(hass, entity_id: str) -> None:
    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )


async def test_each_saved_cleaning_has_a_button_with_its_name(hass, set_up):
    await set_up()

    assert _buttons(hass) == {QUICK: "1001", HALLWAY: "1002"}
    state = hass.states.get(HALLWAY)
    assert state.name == "Vacuum Hallway"
    assert state.attributes["icon"] == "mdi:playlist-play"


async def test_a_press_starts_its_cleaning(hass, set_up, vacuum):
    await set_up()
    vacuum.requests.clear()

    await _press(hass, HALLWAY)

    ((_method, params),) = vacuum.commands()
    assert params["in"] == [{"piid": 43, "value": 1002}]
    assert hass.states.get("vacuum.vacuum").state == "cleaning"


async def test_a_cleaning_added_in_the_app_gets_a_button(hass, set_up, vacuum, wait):
    await set_up()
    vacuum.state["config"] = _config(Quick_cleaning=1001, Hallway=1002, Kitchen=1003)

    await wait(FIVE_MINUTES)

    assert _buttons(hass)["button.vacuum_kitchen"] == "1003"
    assert hass.states.get("button.vacuum_kitchen").state == "unknown"


async def test_a_cleaning_deleted_in_the_app_loses_its_button(
    hass, set_up, vacuum, wait
):
    await set_up()
    vacuum.state["config"] = _config(Hallway=1002)

    await wait(FIVE_MINUTES)

    assert _buttons(hass) == {HALLWAY: "1002"}
    assert hass.states.get(QUICK) is None


async def test_the_last_cleaning_deleted_leaves_no_button(hass, set_up, vacuum, wait):
    await set_up()
    vacuum.state["config"] = _config()

    await wait(FIVE_MINUTES)

    assert _buttons(hass) == {}


async def test_a_cleaning_deleted_while_home_assistant_was_off_loses_its_button(
    hass, set_up, vacuum
):
    entry = await set_up()
    await hass.config_entries.async_unload(entry.entry_id)
    vacuum.state["config"] = _config(Hallway=1002)

    await set_up()

    assert _buttons(hass) == {HALLWAY: "1002"}


async def test_a_cleaning_replaced_under_the_same_name_keeps_the_entity_id(
    hass, set_up, vacuum, wait
):
    await set_up()
    vacuum.state["config"] = _config(Quick_cleaning=1001, Hallway=1009)

    await wait(FIVE_MINUTES)

    assert _buttons(hass) == {QUICK: "1001", HALLWAY: "1009"}
    assert hass.states.get(HALLWAY).state == "unknown"


async def test_a_cleaning_renamed_in_the_app_renames_its_button(
    hass, set_up, vacuum, wait
):
    await set_up()
    vacuum.state["config"] = _config(Quick_cleaning=1001, Entrance=1002)

    await wait(FIVE_MINUTES)

    assert _buttons(hass) == {QUICK: "1001", HALLWAY: "1002"}
    assert hass.states.get(HALLWAY).name == "Vacuum Entrance"


@pytest.mark.parametrize("config", [None, "", "not json"])
async def test_an_unreadable_list_keeps_the_buttons(hass, set_up, vacuum, wait, config):
    await set_up()
    vacuum.state["config"] = config

    await wait(FIVE_MINUTES)

    assert _buttons(hass) == {QUICK: "1001", HALLWAY: "1002"}
    assert hass.states.get(HALLWAY).state == "unknown"


async def test_a_vacuum_that_leaves_the_network_keeps_its_buttons(
    hass, set_up, vacuum, wait
):
    await set_up()
    vacuum.failures[None] = MiotConnectionError("no response")
    await wait(31)
    vacuum.requests.clear()

    await wait(FIVE_MINUTES)

    assert _config_reads(vacuum) == 0
    assert _buttons(hass) == {QUICK: "1001", HALLWAY: "1002"}
    assert hass.states.get(HALLWAY).state == "unavailable"


async def test_the_list_is_read_again_as_soon_as_the_vacuum_is_back(
    hass, set_up, vacuum, wait
):
    await set_up()
    vacuum.failures[None] = MiotConnectionError("no response")
    await wait(31)
    vacuum.failures.clear()
    vacuum.state["config"] = _config(Hallway=1002)

    await wait(31)

    assert _buttons(hass) == {HALLWAY: "1002"}


async def test_pressing_a_cleaning_deleted_a_moment_ago_is_refused(
    hass, set_up, vacuum
):
    await set_up()
    vacuum.state["config"] = _config(Quick_cleaning=1001)
    vacuum.requests.clear()

    with pytest.raises(ServiceValidationError) as raised:
        await _press(hass, HALLWAY)

    await hass.async_block_till_done()
    assert raised.value.translation_key == "custom_cleaning_not_found"
    assert raised.value.translation_placeholders == {
        "name": "Hallway",
        "available": "Quick cleaning",
    }
    assert not vacuum.commands()
    assert _buttons(hass) == {QUICK: "1001"}


async def test_a_press_trusts_the_last_list_when_the_new_one_is_unreadable(
    hass, set_up, vacuum
):
    await set_up()
    vacuum.state["config"] = "not json"
    vacuum.requests.clear()

    await _press(hass, HALLWAY)

    ((_method, params),) = vacuum.commands()
    assert params["in"] == [{"piid": 43, "value": 1002}]


async def test_a_press_that_nobody_answers_tells_why(hass, set_up, vacuum):
    await set_up()
    vacuum.failures["get_properties"] = MiotConnectionError("no response")

    with pytest.raises(HomeAssistantError) as raised:
        await _press(hass, HALLWAY)

    assert raised.value.translation_key == "command_failed"
    assert not vacuum.commands()


@pytest.mark.parametrize("vacuum", ["xiaomi.vacuum.ov71gl"], indirect=True)
async def test_a_model_without_custom_cleanings_has_no_buttons(
    hass, set_up, vacuum, wait
):
    await set_up()

    await wait(FIVE_MINUTES)

    assert _buttons(hass) == {}
    assert _config_reads(vacuum) == 0

"""Every command of every kind of entity, when it works and when it does not."""

import pytest
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant.common import async_fire_time_changed
from xiaomi_vacuum_sdk import MiotConnectionError, MiotDeviceError

from custom_components.xiaomi_vacuum.const import DOMAIN
from tests.installation import installed_entry
from tests.vacuum_device import FakeVacuum, connected

VACUUM = "vacuum.vacuum"
COMMANDS = {
    "start": ("vacuum", "start", VACUUM, {}),
    "pause": ("vacuum", "pause", VACUUM, {}),
    "stop": ("vacuum", "stop", VACUUM, {}),
    "return": ("vacuum", "return_to_base", VACUUM, {}),
    "locate": ("vacuum", "locate", VACUUM, {}),
    "fan speed": ("vacuum", "set_fan_speed", VACUUM, {"fan_speed": "strong"}),
    "send command": ("vacuum", "send_command", VACUUM, {"command": "start_mop"}),
    "zone": (DOMAIN, "clean_zone", VACUUM, {"zones": [[0, 0, 100, 100]]}),
    "remote mode": (DOMAIN, "remote_control", VACUUM, {"command": "enter"}),
    "remote button": (DOMAIN, "remote_control", VACUUM, {"command": "press_up"}),
    "custom cleaning": (
        DOMAIN,
        "start_custom_cleaning",
        VACUUM,
        {"name": "Afternoon cleaning"},
    ),
    "custom cleaning button": (
        "button",
        "press",
        "button.vacuum_afternoon_cleaning",
        {},
    ),
    "button": ("button", "press", "button.vacuum_collect_dust", {}),
    "switch": ("switch", "turn_on", "switch.vacuum_child_lock", {}),
    "select": (
        "select",
        "select_option",
        "select.vacuum_cleanup_path",
        {"option": "quick"},
    ),
    "volume": ("number", "set_value", "number.vacuum_volume", {"value": 40}),
    "interval": (
        "number",
        "set_value",
        "number.vacuum_mop_cleaning_time_interval",
        {"value": 40},
    ),
}


@pytest.fixture
def vacuum() -> FakeVacuum:
    return FakeVacuum("xiaomi.vacuum.d109gl")


@pytest.fixture
async def entry(hass, vacuum, freezer):
    """Set up under the frozen clock: freezing it later fires every timer."""
    entry = installed_entry(vacuum, without=("cloud_ssecurity",))
    entry.add_to_hass(hass)
    with connected(vacuum):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        vacuum.requests.clear()
        yield entry
        await hass.config_entries.async_unload(entry.entry_id)


@pytest.fixture
def wait(hass, freezer):
    async def wait(seconds: float) -> None:
        freezer.tick(seconds)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    return wait


async def _send(hass, name: str) -> None:
    domain, action, entity_id, data = COMMANDS[name]
    await hass.services.async_call(
        domain, action, {"entity_id": entity_id, **data}, blocking=True
    )


def _states(hass) -> dict[str, str]:
    """The state of a button is the time of its press, whatever came of it."""
    return {
        state.entity_id: state.state
        for state in hass.states.async_all()
        if state.domain != "button"
    }


@pytest.mark.parametrize(
    "failure",
    [
        MiotConnectionError("no response"),
        MiotDeviceError("action", -4004, "no response"),
        OSError("no response"),
    ],
    ids=["offline", "refused", "network"],
)
@pytest.mark.parametrize("name", COMMANDS)
@pytest.mark.usefixtures("entry")
async def test_a_failure_is_told_in_the_language_of_the_user(
    hass, vacuum, wait, name, failure
):
    before = _states(hass)
    vacuum.failures |= {"action": failure, "set_properties": failure}
    with pytest.raises(HomeAssistantError) as raised:
        await _send(hass, name)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "command_failed"
    assert "no response" in raised.value.translation_placeholders["error"]
    assert _states(hass) == before
    # The command may have arrived, so the vacuum is read again.
    vacuum.requests.clear()
    await wait(6)
    assert vacuum.polls()


async def test_a_command_is_shown_at_once_and_then_confirmed(hass, vacuum, entry, wait):
    await _send(hass, "volume")
    assert hass.states.get("number.vacuum_volume").state == "40"
    assert not vacuum.polls()
    await wait(6)
    # This vacuum took the command and did not obey.
    assert hass.states.get("number.vacuum_volume").state == "70"


async def test_several_commands_are_followed_by_one_read(hass, vacuum, entry, wait):
    await _send(hass, "volume")
    await wait(3)
    await _send(hass, "switch")
    await wait(3)
    assert not vacuum.polls()
    await wait(3)
    first_reads = [poll[0]["did"] for poll in vacuum.polls()]
    assert first_reads.count("status") == 1


async def test_an_unloaded_entry_is_not_read(hass, vacuum, entry, wait):
    await _send(hass, "volume")
    await hass.config_entries.async_unload(entry.entry_id)
    reads = len(vacuum.polls())
    await wait(6)
    assert len(vacuum.polls()) == reads


async def test_nothing_is_scheduled_after_the_unload(hass, vacuum, entry, wait):
    """A command that ends while the entry unloads arms no timer."""
    coordinator = entry.runtime_data.coordinator
    await hass.config_entries.async_unload(entry.entry_id)
    coordinator.async_schedule_read()
    await wait(6)
    assert not vacuum.polls()

import json

import pytest
from homeassistant.components.diagnostics import REDACTED
from homeassistant.config_entries import ConfigEntryState
from xiaomi_vacuum_sdk import MiotConnectionError

from custom_components.xiaomi_vacuum.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import SAMPLE_ROOM_INFO
from .installation import installed_entry
from .test_compatibility import S20_ROOMS
from .vacuum_device import FakeVacuum, connected
from .xiaomi_cloud import (
    CLIENT_ID,
    PASS_TOKEN,
    SERVICE_TOKEN,
    SSECURITY,
    USER_ID,
    FakeXiaomiCloud,
    online,
)

SECRETS = (SSECURITY, SERVICE_TOKEN, PASS_TOKEN, USER_ID, CLIENT_ID, "0" * 32)


@pytest.fixture
def vacuum(model) -> FakeVacuum:
    vacuum = FakeVacuum(model)
    vacuum.name = "Vacuum of the living person"
    if "room_information" in vacuum.state:
        vacuum.state["room_information"] = SAMPLE_ROOM_INFO
    if model == "xiaomi.vacuum.b108gl":
        vacuum.state["room_information"] = S20_ROOMS
    if "map_obj_name" in vacuum.state:
        vacuum.state["map_obj_name"] = f'{{"obj_name": "{USER_ID}/567/map.bin"}}'
    return vacuum


@pytest.fixture
async def start(hass, vacuum):
    async def set_up(**kwargs):
        entry = installed_entry(vacuum, **kwargs)
        entry.add_to_hass(hass)
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        entries.append(entry)
        return entry

    entries = []
    with connected(vacuum), online(FakeXiaomiCloud(vacuum)):
        yield set_up
        for entry in entries:
            await hass.config_entries.async_unload(entry.entry_id)


async def test_nothing_tells_whose_vacuum_it_is(hass, start, vacuum):
    entry = await start()
    dump = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    private = (vacuum.host, vacuum.mac, vacuum.name, vacuum.device_id, vacuum.mac[-5:])
    rooms = ("Office", "Living room", "Kitchen", "Hall")
    for text in (*SECRETS, *private, *rooms):
        assert text not in dump


@pytest.mark.parametrize("model", ["xiaomi.vacuum.d109gl"])
async def test_they_tell_what_a_report_needs(hass, start):
    payload = await async_get_config_entry_diagnostics(hass, await start())
    assert payload["entry"]["state"] == "loaded"
    assert payload["entry"]["data"]["cloud_country"] == "de"
    assert payload["device"] == {
        "model": "xiaomi.vacuum.d109gl",
        "supported": True,
        "firmware_version": "1.0.0",
        "hardware_version": "rev1",
    }
    state = payload["coordinator_state"]
    assert state["status"] == 2
    assert state["station_status"] == {"mode": 0, "runtime": 0, "total_time": 0}
    assert json.loads(state["room_information"]) == {
        "rooms": [{"id": 10, "name": REDACTED}, {"id": 28, "name": REDACTED}],
        "map_uid": 5,
    }
    assert payload["coordinator_last_update_success"] is True
    assert payload["has_cloud_session"] is True


@pytest.mark.parametrize("model", ["xiaomi.vacuum.d109gl"])
async def test_an_entry_without_an_account(hass, start):
    entry = await start(without=("cloud_ssecurity",))
    payload = await async_get_config_entry_diagnostics(hass, entry)
    assert payload["has_cloud_session"] is False


@pytest.mark.parametrize("model", ["xiaomi.vacuum.d109gl"])
async def test_an_entry_whose_setup_failed(hass, start, vacuum):
    vacuum.failures[None] = MiotConnectionError("no response")
    entry = await start(without=("device_info",))
    assert entry.state is ConfigEntryState.SETUP_RETRY
    payload = await async_get_config_entry_diagnostics(hass, entry)
    assert payload["entry"]["state"] == "setup_retry"
    assert payload["device"]["model"] is None
    assert payload["coordinator_state"] is None


@pytest.mark.parametrize("model", ["xiaomi.vacuum.d109gl"])
async def test_a_vacuum_that_never_answered(hass, start, vacuum):
    vacuum.failures[None] = MiotConnectionError("no response")
    payload = await async_get_config_entry_diagnostics(hass, await start())
    assert payload["entry"]["state"] == "loaded"
    assert payload["device"]["model"] == "xiaomi.vacuum.d109gl"
    assert payload["coordinator_state"] is None
    assert payload["coordinator_last_update_success"] is False

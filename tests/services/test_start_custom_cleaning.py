import json

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.service import async_get_all_descriptions
from xiaomi_vacuum_sdk import MiotConnectionError

from custom_components.xiaomi_vacuum.const import DOMAIN
from tests.installation import installed_entry
from tests.vacuum_device import FakeVacuum, connected
from tests.xiaomi_cloud import FakeXiaomiCloud, online

_CONFIG = json.dumps(
    {
        "user_labels": [
            {"id": 836314484, "name": "Afternoon cleaning"},
            {"id": 131206493, "name": "Litter box"},
        ]
    }
)


@pytest.fixture
def vacuum(request) -> FakeVacuum:
    vacuum = FakeVacuum(getattr(request, "param", "xiaomi.vacuum.d109gl"))
    vacuum.state["config"] = _CONFIG
    return vacuum


@pytest.fixture
async def setup(hass, vacuum):
    """Set up the vacuum with nobody waiting for the reads in the background."""
    entry = installed_entry(vacuum)
    entry.add_to_hass(hass)

    async def set_up():
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        return entry

    with connected(vacuum), online(FakeXiaomiCloud(vacuum)):
        yield set_up
        await hass.config_entries.async_unload(entry.entry_id)


async def _options(hass) -> list[str]:
    description = (await async_get_all_descriptions(hass))[DOMAIN][
        "start_custom_cleaning"
    ]
    assert description["target"]["entity"] == [
        {"integration": DOMAIN, "domain": ["vacuum"]}
    ]
    selector = description["fields"]["name"]["selector"]["select"]
    # A cleaning saved after the list was read still has to be accepted.
    assert selector["custom_value"] is True
    return selector["options"]


async def _start(hass, name: str) -> None:
    await hass.services.async_call(
        DOMAIN,
        "start_custom_cleaning",
        {"entity_id": "vacuum.vacuum", "name": name},
        blocking=True,
    )


async def test_the_saved_cleanings_are_offered(hass, setup):
    await setup()
    assert await _options(hass) == ["Afternoon cleaning", "Litter box"]


@pytest.mark.parametrize("config", [None, "", "not json"])
async def test_a_vacuum_without_saved_cleanings_offers_none(
    hass, setup, vacuum, config
):
    vacuum.state["config"] = config
    await setup()
    assert await _options(hass) == []


async def test_the_cleanings_are_not_part_of_the_polls(setup, vacuum):
    await setup()
    reads = [
        [request["did"] for request in poll]
        for poll in vacuum.polls()
        if any(request["did"] == "config" for request in poll)
    ]
    assert reads == [["config"]]


@pytest.mark.parametrize("vacuum", ["xiaomi.vacuum.ov71gl"], indirect=True)
async def test_a_model_without_custom_cleanings_is_not_asked(hass, setup, vacuum):
    await setup()
    assert await _options(hass) == []


async def test_the_cleanings_are_read_when_the_vacuum_comes_back(hass, setup, vacuum):
    vacuum.failures[None] = MiotConnectionError("no response")
    entry = await setup()
    assert await _options(hass) == []
    vacuum.failures.clear()
    for _ in range(2):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert await _options(hass) == ["Afternoon cleaning", "Litter box"]
    configs = [poll for poll in vacuum.polls() if poll[0]["did"] == "config"]
    assert len(configs) == 1


async def test_a_read_that_fails_does_not_fail_the_setup(hass, setup, vacuum):
    entry = await setup()
    await hass.config_entries.async_unload(entry.entry_id)
    answer = vacuum.answer

    def refuse_the_config(transport, method, params):
        if method == "get_properties" and params[0]["did"] == "config":
            msg = "timeout"
            raise MiotConnectionError(msg)
        return answer(transport, method, params)

    vacuum.answer = refuse_the_config
    await setup()
    assert hass.states.get("vacuum.vacuum").state == "docked"


async def test_a_cleaning_is_started_by_its_name(hass, setup, vacuum):
    await setup()
    vacuum.requests.clear()
    await _start(hass, "  litter BOX ")
    ((_method, params),) = vacuum.commands()
    assert params["in"] == [{"piid": 43, "value": 131206493}]
    assert hass.states.get("vacuum.vacuum").state == "cleaning"


async def test_the_action_reads_the_cleanings_again(hass, setup, vacuum):
    await setup()
    vacuum.state["config"] = '{"user_labels":[{"id":5,"name":"New"}]}'
    await _start(hass, "New")
    assert await _options(hass) == ["New"]


async def test_an_unknown_name_is_refused_with_the_ones_there_are(hass, setup, vacuum):
    await setup()
    vacuum.requests.clear()
    with pytest.raises(ServiceValidationError) as raised:
        await _start(hass, "Litter")
    assert raised.value.translation_key == "custom_cleaning_not_found"
    assert raised.value.translation_placeholders == {
        "name": "Litter",
        "available": "Afternoon cleaning, Litter box",
    }
    assert not vacuum.commands()

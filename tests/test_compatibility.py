"""
Contract with the installations that already exist, for every supported model.

``contract/<model>.json`` holds what an installation of that model has stored in
the registries or uses in automations (entities, unique ids, options, units,
attributes), the addresses each poll reads and the payload each command sends. It
may only change together with a migration.

Run with ``WRITE_CONTRACT=1`` to write the file of a model that has none yet. An
existing file is never written over.
"""

import base64
import json
import os
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service import async_get_all_descriptions
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.xiaomi_vacuum.const import DOMAIN

from .conftest import MODEL_FIXTURES
from .vacuum_device import FakeVacuum, connected
from .xiaomi_cloud import (
    CLIENT_ID,
    PASS_TOKEN,
    SERVICE_TOKEN,
    SSECURITY,
    USER_ID,
    FakeXiaomiCloud,
    fault_message,
    online,
)

CONTRACT_DIR = Path(__file__).parent / "contract"
ICONS = json.loads(
    (Path(__file__).parent / "contract" / "icons.json").read_text(encoding="utf-8")
)
ENTRY_ID = "01JXIAOMIVACUUMENTRY000001"
MAP_KEY = f"xiaomi_vacuum.map_{ENTRY_ID}"
CACHED_MAP = {
    "png_b64": base64.b64encode(b"\x89PNG cached").decode(),
    "calibration": {
        "origin_x": -2750.0,
        "origin_y": -7800.0,
        "resolution": 50.0,
        "width": 115,
        "height": 241,
        "scale": 8.0,
        "border": 12,
    },
    "rooms": [{"id": "1", "name": "Living room"}, {"id": "2", "name": ""}],
}
S20_ROOMS = json.dumps(
    {
        "version": 2,
        "room_attrs": [
            [
                *("id", "room_name", "fan_level", "water_level"),
                *("clean_mode", "clean_times", "mop_mode", "on"),
            ],
            [3, "Living room", 4, 3, 1, 1, 0, False],
            [4, "Kitchen", 4, 3, 3, 1, 0, False],
            [5, "Hall", 4, 3, 3, 1, 0, True],
        ],
    }
)
#: Attributes that change on every start.
VOLATILE_ATTRIBUTES = frozenset({"access_token", "entity_picture", "icon"})
REMOTE_COMMANDS = (
    *("enter", "press_up", "lift_up", "press_left", "lift_left"),
    *("press_right", "lift_right", "exit"),
)


def installed_entry(vacuum: FakeVacuum, **data: Any) -> MockConfigEntry:
    """An entry as a finished setup of the previous releases left it."""
    device_id = f"did-{vacuum.model.rsplit('.', 1)[-1]}"
    return MockConfigEntry(
        domain=DOMAIN,
        entry_id=ENTRY_ID,
        version=1,
        title=vacuum.name,
        unique_id=vacuum.mac,
        data={
            "host": vacuum.host,
            "token": "0" * 32,
            "name": vacuum.name,
            "cloud_country": "de",
            "cloud_ssecurity": SSECURITY,
            "cloud_service_token": SERVICE_TOKEN,
            "cloud_user_id": USER_ID,
            "cloud_pass_token": PASS_TOKEN,
            "cloud_device_id": CLIENT_ID,
            "device_info": {
                "model": vacuum.model,
                "mac_address": vacuum.mac,
                "firmware_version": vacuum.firmware,
                "hardware_version": "rev1",
            },
            "cloud_device": {
                "device_id": device_id,
                "name": vacuum.name,
                "model": vacuum.model,
                "country": "de",
                "local_ip": vacuum.host,
                "mac": vacuum.mac,
            },
            **data,
        },
    )


@pytest.fixture
def vacuum(model) -> FakeVacuum:
    vacuum = FakeVacuum(model)
    if model == "xiaomi.vacuum.b108gl":
        vacuum.state["room_information"] = S20_ROOMS
    return vacuum


@pytest.fixture
def cloud(vacuum):
    cloud = FakeXiaomiCloud(vacuum)
    cloud.messages = [fault_message(68, "Mop pads need to be rinsed")]
    return cloud


@pytest.fixture
def cached_map(hass_storage) -> None:
    hass_storage[MAP_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": MAP_KEY,
        "data": CACHED_MAP,
    }


@pytest.fixture
async def installed(hass, vacuum, cloud, cached_map, enable_custom_integrations):
    """Set up an entry of a previous release, with its vacuum and its cloud."""
    entry = installed_entry(vacuum)
    entry.add_to_hass(hass)
    with connected(vacuum), online(cloud):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        yield entry
        if entry.state is ConfigEntryState.LOADED:
            await hass.config_entries.async_unload(entry.entry_id)


def _plain(value: Any) -> Any:
    return json.loads(json.dumps(value, default=sorted))


def _device(hass) -> dict[str, Any]:
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), ENTRY_ID)
    return _plain(
        {
            "identifiers": [list(item) for item in device.identifiers],
            "connections": [list(item) for item in device.connections],
            "name": device.name,
            "manufacturer": device.manufacturer,
            "model": device.model,
            "sw_version": device.sw_version,
            "hw_version": device.hw_version,
        }
    )


def _registry_entries(hass) -> list[er.RegistryEntry]:
    """Return the entities by id: the platforms are set up in no fixed order."""
    entries = er.async_entries_for_config_entry(er.async_get(hass), ENTRY_ID)
    return sorted(entries, key=lambda entry: entry.entity_id)


def _entities(hass) -> dict[str, Any]:
    entities = {}
    for entry in _registry_entries(hass):
        state = hass.states.get(entry.entity_id)
        entities[entry.entity_id] = {
            "unique_id": entry.unique_id,
            "translation_key": entry.translation_key,
            "entity_category": entry.entity_category,
            "supported_features": entry.supported_features,
            # The state of an image is the moment it changed.
            "state": None if entry.domain == "image" else state.state,
            "attributes": {
                name: value
                for name, value in state.attributes.items()
                if name not in VOLATILE_ATTRIBUTES
            },
        }
    return _plain(entities)


async def _polls(hass, vacuum: FakeVacuum) -> list[Any]:
    """Return what one poll asks: the address of every property, in order."""
    vacuum.requests.clear()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done(wait_background_tasks=True)
    return [
        [
            [request["did"], request["siid"], request["piid"]]
            if isinstance(request, dict)
            else request
            for request in params
        ]
        if method == "get_properties"
        else [method, params]
        for method, params in vacuum.requests
    ]


class _Recorder:
    """Calls actions and keeps what each one sends, to the vacuum or the cloud."""

    def __init__(self, hass, vacuum: FakeVacuum, cloud: FakeXiaomiCloud) -> None:
        self._hass = hass
        self._vacuum = vacuum
        self._cloud = cloud
        self.sent: dict[str, Any] = {}

    async def call(
        self, name: str, domain: str, action: str, /, entity_id: str, **data: Any
    ) -> None:
        data = {"entity_id": entity_id, **data}
        await self.keep(
            name, self._hass.services.async_call(domain, action, data, blocking=True)
        )

    async def keep(self, name: str, command) -> None:
        self._vacuum.requests.clear()
        self._cloud.actions.clear()
        await command
        assert name not in self.sent
        self.sent[name] = [
            *self._vacuum.commands(),
            *(["cloud action", params] for params in self._cloud.actions),
        ]


async def _vacuum_commands(hass, recorder: _Recorder, target: str) -> None:
    entity = hass.data["vacuum"].get_entity(target)
    for action in ("start", "pause", "return_to_base", "locate", "stop"):
        await recorder.call(action, "vacuum", action, target)
    await recorder.call("return again", "vacuum", "return_to_base", target)
    await recorder.call("resume", "vacuum", "start", target)
    for speed in entity.fan_speed_list or []:
        await recorder.call(
            f"fan speed {speed}", "vacuum", "set_fan_speed", target, fan_speed=speed
        )
    for command in entity.spec.send_commands:
        await recorder.call(
            f"send {command}", "vacuum", "send_command", target, command=command
        )
    if entity.spec.actions.start_zone_sweep is not None:
        zones = [[260, 250, 890, 750], [890, 1750, 260, 1250]]
        await recorder.call("zones", DOMAIN, "clean_zone", target, zones=zones)
        await recorder.call(
            "zones twice", DOMAIN, "clean_zone", target, zones=zones, repeats=2
        )
    if entity.spec.actions.remote_control is not None:
        for command in REMOTE_COMMANDS:
            await recorder.call(
                f"remote {command}", DOMAIN, "remote_control", target, command=command
            )
    if entity.spec.actions.start_user_define_sweep is not None:
        await recorder.call(
            "custom cleaning",
            DOMAIN,
            "start_custom_cleaning",
            target,
            name="afternoon cleaning",
        )
    if segments := await entity.async_get_segments():
        recorder.sent["rooms"] = [[segment.id, segment.name] for segment in segments]
        await recorder.keep(
            "clean rooms",
            entity.async_clean_segments([segments[-1].id, segments[0].id]),
        )


async def _setting_commands(recorder: _Recorder, entry: er.RegistryEntry) -> None:
    target = entry.entity_id
    match entry.domain:
        case "button":
            await recorder.call(f"press {target}", "button", "press", target)
        case "switch":
            for action in ("turn_on", "turn_off"):
                await recorder.call(f"{action} {target}", "switch", action, target)
        case "number":
            await recorder.call(
                f"set {target}", "number", "set_value", target, value=42
            )
        case "select":
            for option in entry.capabilities["options"]:
                await recorder.call(
                    f"select {target} {option}",
                    "select",
                    "select_option",
                    target,
                    option=option,
                )


async def _commands(hass, vacuum: FakeVacuum, cloud: FakeXiaomiCloud) -> dict[str, Any]:
    recorder = _Recorder(hass, vacuum, cloud)
    entries = _registry_entries(hass)
    target = next(entry.entity_id for entry in entries if entry.domain == "vacuum")
    await _vacuum_commands(hass, recorder, target)
    for entry in entries:
        await _setting_commands(recorder, entry)
    return _plain(recorder.sent)


def _contract(model: str, current: dict[str, Any]) -> dict[str, Any]:
    path = CONTRACT_DIR / f"{model}.json"
    if not path.exists() and os.environ.get("WRITE_CONTRACT"):
        path.write_text(
            json.dumps(current, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    assert path.exists(), f"no contract for {model}: run once with WRITE_CONTRACT=1"
    return json.loads(path.read_text(encoding="utf-8"))


async def test_the_contract_of_every_model(hass, model, vacuum, cloud, installed):
    current = {
        "device": _device(hass),
        "entities": _entities(hass),
        "poll": await _polls(hass, vacuum),
        "commands": await _commands(hass, vacuum, cloud),
    }
    contract = _contract(model, current)
    assert current["device"] == contract["device"]
    assert set(current["entities"]) == set(contract["entities"])
    for entity_id, expected in contract["entities"].items():
        entity = current["entities"][entity_id]
        # Attributes that Home Assistant adds later are not a difference.
        attributes = {
            name: entity["attributes"].get(name) for name in expected["attributes"]
        }
        assert {**entity, "attributes": attributes} == expected, entity_id
    assert current["poll"] == contract["poll"]
    assert current["commands"] == contract["commands"]


def test_every_model_has_a_contract():
    models = {path.stem for path in CONTRACT_DIR.glob("*.json")} - {"icons"}
    assert models == set(MODEL_FIXTURES)


async def test_entities_keep_their_icons(hass, installed):
    """Whether Home Assistant reads it from ``icons.json`` or from the entity."""
    from homeassistant.helpers.icon import async_get_icons

    files = (await async_get_icons(hass, "entity", {DOMAIN})).get(DOMAIN, {})
    for entry in _registry_entries(hass):
        icon = ICONS["entity"].get(entry.domain, {}).get(entry.translation_key)
        of_the_files = files.get(entry.domain, {}).get(entry.translation_key, {})
        state = hass.states.get(entry.entity_id)
        assert (state.attributes.get("icon") or of_the_files.get("default")) == icon


async def test_the_actions_keep_their_fields_and_icons(hass, installed):
    from homeassistant.helpers.icon import async_get_icons

    icons = (await async_get_icons(hass, "services", {DOMAIN}))[DOMAIN]
    for action, icon in ICONS["services"].items():
        assert icons[action]["service"] == icon
    actions = (await async_get_all_descriptions(hass))[DOMAIN]
    assert {name: set(action["fields"]) for name, action in actions.items()} == {
        "clean_zone": {"zones", "repeats"},
        "remote_control": {"command"},
        "start_custom_cleaning": {"name"},
        "refresh_fault_history": set(),
    }


@pytest.mark.parametrize("model", ["xiaomi.vacuum.d109gl"])
async def test_what_the_entry_has_stored_stays_as_it_is(hass, vacuum, installed):
    assert installed.version == 1
    assert installed.unique_id == vacuum.mac
    assert dict(installed.data) == dict(installed_entry(vacuum).data)


@pytest.mark.parametrize("model", ["xiaomi.vacuum.d109gl"])
async def test_the_map_stored_by_a_previous_release_is_served(hass, installed):
    from homeassistant.components.image import async_get_image

    (image,) = hass.states.async_entity_ids("image")
    assert (await async_get_image(hass, image)).content == b"\x89PNG cached"
    attributes = hass.states.get(image).attributes
    assert attributes["calibration"] == CACHED_MAP["calibration"]


@pytest.mark.parametrize("model", ["xiaomi.vacuum.d109gl"])
async def test_an_entry_without_a_cloud_session_stays_local(
    hass, vacuum, cloud, enable_custom_integrations
):
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id=ENTRY_ID,
        title=vacuum.name,
        unique_id=vacuum.mac,
        data={"host": vacuum.host, "token": "0" * 32, "name": vacuum.name},
    )
    entry.add_to_hass(hass)
    with connected(vacuum), online(cloud):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert hass.states.get("vacuum.vacuum").state == "docked"
        assert not hass.states.async_entity_ids("image")
        assert not cloud.requests
        await hass.config_entries.async_unload(entry.entry_id)

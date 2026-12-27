"""
End-to-end behaviour for the first-generation Mi Robot Vacuum (rockrobo.vacuum.v1).

The model predates MIoT: its state is read with named miIO getters and every
action is a sequence of named commands, carried by the miIO device protocol.
It has no rooms, mop or dock settings, but keeps a sensor-cleaning countdown
the MIoT models lack. Its cloud map uses the Roborock block format.
"""

import gzip
import struct
from dataclasses import replace
from unittest.mock import MagicMock

import pytest
from homeassistant.components.vacuum.const import VacuumActivity
from homeassistant.config_entries import ConfigEntryState
from xiaomi_vacuum_sdk import (
    MapRenderer,
    MiotError,
    RenderOptions,
    RoborockMapDecoder,
)

from custom_components.xiaomi_vacuum.api import XiaomiVacuumApiClientError
from custom_components.xiaomi_vacuum.const import DOMAIN  # noqa: F401
from custom_components.xiaomi_vacuum.spec import (
    MODELS,
    ROCKROBO_V1,
    EntityKey,
    MiioProtocol,
    PlainFaultReading,
    Property,
    RoborockMapFormat,
)
from tests.conftest import MODEL_FIXTURES, with_fault

_MODEL = "rockrobo.vacuum.v1"
VACUUM_ID = "vacuum.mi_robot"


async def _setup(setup_model):
    return await setup_model(_MODEL)


async def _report(hass, entry, **values):
    coordinator = entry.runtime_data.coordinator
    state = replace(coordinator.data, **values)
    coordinator.async_set_updated_data(with_fault(state, state.fault))
    await hass.async_block_till_done()


def test_rockrobo_v1_is_registered_with_the_miio_protocol():
    assert MODELS[_MODEL] is ROCKROBO_V1
    assert isinstance(ROCKROBO_V1.protocol, MiioProtocol)
    assert isinstance(ROCKROBO_V1.fault_reading, PlainFaultReading)
    assert ROCKROBO_V1.room_cleaning is None
    assert ROCKROBO_V1.fault_event is None


async def test_rockrobo_v1_parses_the_miio_replies(hass, setup_model):
    """Each getter is sent once and every field converts as its binding says."""
    entry, device = await _setup(setup_model)
    assert entry.state == ConfigEntryState.LOADED
    data = entry.runtime_data.coordinator.data
    expected = MODEL_FIXTURES[_MODEL]["state"]
    assert {name: getattr(data, name) for name in expected} == expected
    sent = [call.args[0] for call in device.send.await_args_list]
    assert sorted(set(sent)) == [
        "get_clean_record",
        "get_clean_summary",
        "get_consumable",
        "get_map_v1",
        "get_status",
    ]
    assert len(sent) == len(set(sent))
    device.get_properties.assert_not_awaited()


async def test_rockrobo_v1_entities(hass, setup_model):
    await _setup(setup_model)
    assert hass.states.get(VACUUM_ID).state == VacuumActivity.DOCKED
    assert hass.states.get("sensor.mi_robot_status").state == "charging"
    assert hass.states.get("sensor.mi_robot_battery").state == "100"
    assert hass.states.get("sensor.mi_robot_main_brush_life").state == "75"
    assert hass.states.get("sensor.mi_robot_filter_time_left").state == "74"
    assert hass.states.get("sensor.mi_robot_sensor_cleaning_time_left").state == "29"
    assert hass.states.get("sensor.mi_robot_total_cleanings").state == "390"
    assert hass.states.get("sensor.mi_robot_total_cleaned_area").state == "10267.87"
    buttons = {s.entity_id for s in hass.states.async_all("button")}
    assert buttons == {
        "button.mi_robot_reset_main_brush",
        "button.mi_robot_reset_side_brush",
        "button.mi_robot_reset_filter",
        "button.mi_robot_reset_sensor_cleaning",
    }
    assert hass.states.async_all("select") == []
    assert hass.states.async_all("switch") == []
    assert hass.states.async_all("number") == []


async def test_rockrobo_v1_lists_its_four_fan_speeds(hass, setup_model):
    await _setup(setup_model)
    state = hass.states.get(VACUUM_ID)
    assert state.attributes["fan_speed_list"] == [
        "silent",
        "basic",
        "strong",
        "full_speed",
    ]
    assert state.attributes["fan_speed"] == "full_speed"


@pytest.mark.parametrize(
    ("service", "commands"),
    [
        ("start", [("app_start", [])]),
        ("pause", [("app_pause", [])]),
        ("stop", [("app_stop", [])]),
        ("return_to_base", [("app_pause", []), ("app_charge", [])]),
        ("locate", [("find_me", [""])]),
    ],
)
async def test_rockrobo_v1_vacuum_services_send_miio_commands(
    hass, setup_model, service, commands
):
    _entry, device = await _setup(setup_model)
    device.send.reset_mock()
    await hass.services.async_call(
        "vacuum", service, {"entity_id": VACUUM_ID}, blocking=True
    )
    sent = [
        (call.args[0], call.args[1])
        for call in device.send.await_args_list
        if not call.args[0].startswith("get_")
    ]
    assert sent == commands
    device.call_action.assert_not_awaited()


async def test_rockrobo_v1_resumes_a_paused_job_with_app_start(hass, setup_model):
    entry, device = await _setup(setup_model)
    await _report(hass, entry, status=10)
    device.send.reset_mock()
    await hass.services.async_call(
        "vacuum", "start", {"entity_id": VACUUM_ID}, blocking=True
    )
    device.send.assert_any_await("app_start", [])


async def test_rockrobo_v1_fan_speed_writes_set_custom_mode(hass, setup_model):
    _entry, device = await _setup(setup_model)
    await hass.services.async_call(
        "vacuum",
        "set_fan_speed",
        {"entity_id": VACUUM_ID, "fan_speed": "basic"},
        blocking=True,
    )
    device.send.assert_any_await("set_custom_mode", [60])
    device.set_property.assert_not_awaited()


@pytest.mark.parametrize(
    ("button", "consumable"),
    [
        ("reset_main_brush", "main_brush_work_time"),
        ("reset_side_brush", "side_brush_work_time"),
        ("reset_filter", "filter_work_time"),
        ("reset_sensor_cleaning", "sensor_dirty_time"),
    ],
)
async def test_rockrobo_v1_reset_buttons_reset_the_consumable(
    hass, setup_model, button, consumable
):
    _entry, device = await _setup(setup_model)
    await hass.services.async_call(
        "button", "press", {"entity_id": f"button.mi_robot_{button}"}, blocking=True
    )
    device.send.assert_any_await("reset_consumable", [consumable])


async def test_rockrobo_v1_error_code_forces_error(hass, setup_model):
    entry, _device = await _setup(setup_model)
    await _report(hass, entry, status=12, fault=8)
    assert hass.states.get(VACUUM_ID).state == VacuumActivity.ERROR
    assert hass.states.get("sensor.mi_robot_error_code").state == "8"


async def test_rockrobo_v1_reads_the_object_form_of_the_summary(hass, setup_model):
    """Later firmware returns the summary as an object with the same fields."""
    entry, device = await _setup(setup_model)
    replies = {
        **MODEL_FIXTURES[_MODEL]["replies"],
        "get_clean_summary": {
            "clean_time": 120,
            "clean_area": 2500000,
            "clean_count": 3,
            "records": [],
        },
    }
    device.send.side_effect = lambda method, _params=None: replies[method]
    state = await entry.runtime_data.client.async_get_state()
    assert state.total_clean_time == 2
    assert state.total_clean_area == 2.5
    assert state.total_clean_count == 3


@pytest.mark.parametrize(
    ("replies", "expected"),
    [
        ({"get_status": []}, None),
        ({"get_status": "unknown_method"}, None),
        ({"get_status": [{"state": [1]}]}, None),
        ({"get_consumable": [{"main_brush_work_time": 2_000_000}]}, 0),
    ],
    ids=["empty", "string", "nested", "worn-out"],
)
async def test_rockrobo_v1_tolerates_unexpected_replies(
    hass, setup_model, replies, expected
):
    entry, device = await _setup(setup_model)
    merged = {**MODEL_FIXTURES[_MODEL]["replies"], **replies}
    device.send.side_effect = lambda method, _params=None: merged[method]
    state = await entry.runtime_data.client.async_get_state()
    name = {
        "get_status": "status",
        "get_consumable": "main_brush_life",
    }[next(iter(replies))]
    assert getattr(state, name) == expected


async def test_rockrobo_v1_reads_miio_properties_on_demand(hass, setup_model):
    entry, _device = await _setup(setup_model)
    values = await entry.runtime_data.client.async_read_properties(
        [Property.BATTERY_LEVEL, Property.FILTER_TIME_LEFT]
    )
    assert values == {"battery_level": 100, "filter_time_left": 74}


async def test_rockrobo_v1_refuses_to_write_a_read_only_miio_property(
    hass, setup_model
):
    entry, _device = await _setup(setup_model)
    with pytest.raises(XiaomiVacuumApiClientError, match="no command to write it"):
        await entry.runtime_data.client.async_set_property(
            Property.BATTERY_LEVEL, value=1
        )


async def test_rockrobo_v1_has_a_map_but_no_mop_or_room_entities(hass, setup_model):
    await _setup(setup_model)
    entities = ROCKROBO_V1.entities
    assert EntityKey.MOP_PAD_SENSOR not in entities
    assert EntityKey.SWEEP_MOP_TYPE_SELECT not in entities
    assert EntityKey.MAP_IMAGE in entities
    assert EntityKey.SENSOR_DIRTY_TIME_LEFT_SENSOR in entities
    assert set(ROCKROBO_V1.send_commands) == {"continue_sweep"}


def _rr_map(*pixels: int) -> bytes:
    """A gzip ``rr`` blob whose image block is a single row of pixels."""
    header = struct.pack("<iiii", 0, 0, 1, len(pixels))
    block = struct.pack("<HHi", 2, 8 + len(header), len(pixels)) + header
    return gzip.compress(
        b"rr" + struct.pack("<H", 20) + bytes(16) + block + bytes(pixels)
    )


async def test_rockrobo_v1_draws_the_roborock_map(hass, setup_model):
    _entry, _device = await _setup(setup_model)
    assert isinstance(ROCKROBO_V1.map_format, RoborockMapFormat)
    assert not ROCKROBO_V1.map_format.carries_rooms
    assert ROCKROBO_V1.map_format.url_endpoints == ("/home/getmapfileurl",)
    rendered = ROCKROBO_V1.map_format.render(
        MapRenderer(RenderOptions()),
        _rr_map(0x01, 0xFF, 0xFF, 0x07),
        model=_MODEL,
        device_id="1",
    )
    assert rendered is not None
    assert rendered.png.startswith(b"\x89PNG")


def test_rockrobo_v1_ignores_an_undrawable_map():
    assert (
        ROCKROBO_V1.map_format.render(
            MagicMock(), b"not a map", model=_MODEL, device_id="1"
        )
        is None
    )


async def test_rockrobo_v1_survives_a_failing_map_getter(hass, setup_model):
    entry, device = await _setup(setup_model)
    replies = MODEL_FIXTURES[_MODEL]["replies"]

    def _send(method, _params=None):
        if method == "get_map_v1":
            msg = "timeout"
            raise MiotError(msg)
        return replies[method]

    device.send.side_effect = _send
    state = await entry.runtime_data.client.async_get_state()
    assert state.map_obj_name is None
    assert state.status == 8


async def test_rockrobo_v1_still_fails_when_the_status_getter_fails(hass, setup_model):
    entry, device = await _setup(setup_model)
    device.send.side_effect = MiotError("timeout")
    with pytest.raises(XiaomiVacuumApiClientError):
        await entry.runtime_data.client.async_get_state()


@pytest.mark.parametrize("pixels", [(0x00, 0x00, 0xFF, 0x01, 0x00), (0xFF, 0x01)])
def test_rockrobo_v1_frames_the_mapped_area_with_an_even_margin(pixels):
    rendered = ROCKROBO_V1.map_format.render(
        MagicMock(), _rr_map(*pixels), model=_MODEL, device_id="1"
    )
    assert rendered is not None
    map_data = rendered.map_data
    assert (map_data.width, map_data.height) == (42, 41)
    assert map_data.origin_x == (pixels.index(0xFF) - 20) * 50
    assert map_data.origin_y == -20 * 50


def test_rockrobo_v1_keeps_an_empty_grid_as_it_is():
    rendered = ROCKROBO_V1.map_format.render(
        MagicMock(), _rr_map(0x00, 0x00), model=_MODEL, device_id="1"
    )
    assert rendered is not None
    assert (rendered.map_data.width, rendered.map_data.height) == (2, 1)


def test_rockrobo_v1_framing_keeps_every_cell_in_place():
    """Each non-empty cell stays at the same device position after framing."""

    def _cells(map_data):
        return {
            (
                map_data.origin_x + index % map_data.width * map_data.resolution,
                map_data.origin_y + index // map_data.width * map_data.resolution,
                value,
            )
            for index, value in enumerate(map_data.pixels)
            if value
        }

    blob = _rr_map(0x00, 0x01, 0x00, 0xFF, 0x07, 0x00)
    rendered = ROCKROBO_V1.map_format.render(
        MagicMock(), blob, model=_MODEL, device_id="1"
    )
    assert rendered is not None
    assert _cells(rendered.map_data) == _cells(RoborockMapDecoder().decode(blob))


def test_rockrobo_v1_framing_keeps_a_wall_drawn_beyond_the_mapped_area():
    wall = struct.pack("<HHHH", 0, 0, 5000, 3000)
    header = struct.pack("<HHih", 10, 10, len(wall), 1)
    blob = gzip.decompress(_rr_map(0xFF)) + header + wall
    rendered = ROCKROBO_V1.map_format.render(
        MagicMock(), blob, model=_MODEL, device_id="1"
    )
    assert rendered is not None
    map_data = rendered.map_data
    assert map_data.virtual_walls
    assert (map_data.width, map_data.height) == (100 + 1 + 40, 60 + 1 + 40)


async def test_rockrobo_v1_cleaning_sensors(hass, setup_model):
    _entry, device = await _setup(setup_model)
    device.send.assert_any_await("get_clean_record", [1796298182])
    assert hass.states.get("sensor.mi_robot_last_clean_area").state == "3.2"
    assert float(hass.states.get("sensor.mi_robot_last_clean_duration").state) == 2.3
    start = hass.states.get("sensor.mi_robot_last_clean_start").state
    end = hass.states.get("sensor.mi_robot_last_clean_end").state
    assert start == "2026-12-25T12:00:00+00:00"
    assert end == "2026-12-25T12:02:20+00:00"


async def test_rockrobo_v1_reads_the_object_form_of_a_clean_record(hass, setup_model):
    entry, device = await _setup(setup_model)
    replies = {
        **MODEL_FIXTURES[_MODEL]["replies"],
        "get_clean_summary": {"records": [7]},
        "get_clean_record": [
            {"begin": 100, "end": 220, "duration": 90, "area": 4_000_000}
        ],
    }
    device.send.side_effect = lambda method, *_args: replies[method]
    await entry.runtime_data.coordinator.async_refresh()
    data = entry.runtime_data.coordinator.data
    assert data.last_clean_start == 100
    assert data.last_clean_duration == 90
    assert data.last_clean_area == 4
    device.send.assert_any_await("get_clean_record", [7])


@pytest.mark.parametrize("records", [[], None])
async def test_rockrobo_v1_without_a_record_asks_for_none(hass, setup_model, records):
    entry, device = await _setup(setup_model)
    replies = {
        **MODEL_FIXTURES[_MODEL]["replies"],
        "get_clean_summary": {"records": records},
    }
    device.send.side_effect = lambda method, *_args: replies[method]
    device.send.reset_mock()
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert "get_clean_record" not in [c.args[0] for c in device.send.await_args_list]
    assert hass.states.get("sensor.mi_robot_last_clean_start").state == "unknown"

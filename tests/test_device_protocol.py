"""
Device protocols: MIoT addresses and named miIO commands.

The miIO protocol is exercised on a synthetic spec rather than a real model:
it holds every binding shape a model that predates MIoT can declare.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from xiaomi_vacuum_sdk import ActionAddress, MiotAckTimeoutError

from custom_components.xiaomi_vacuum.api import (
    XiaomiVacuumApiClient,
    XiaomiVacuumApiClientError,
)
from custom_components.xiaomi_vacuum.spec import (
    D109GL,
    MODELS,
    DeviceProtocolError,
    MiioProtocol,
    MiotProtocol,
    ModelActions,
    ModelSpec,
    Property,
    StatusSlug,
    is_miio_action,
    is_miio_field,
)

_MIIO_SPEC = ModelSpec(
    model="test.vacuum.miio",
    name="Test miIO vacuum",
    property_mapping={
        Property.STATUS: {"method": "get_status", "key": "state"},
        Property.FAULT: {"method": "get_status", "key": "error_code"},
        Property.BATTERY_LEVEL: {"method": "get_status", "key": "battery"},
        Property.FAN_SPEED: {
            "method": "get_status",
            "key": "fan_power",
            "setter": "set_custom_mode",
        },
        Property.CLEANING_AREA: {
            "method": "get_status",
            "key": "clean_area",
            "divisor": 1_000_000,
        },
        Property.MAIN_BRUSH_LIFE: {
            "method": "get_consumable",
            "key": "main_brush_work_time",
            "lifetime": 1000 * 3600,
            "lifetime_unit": "percent_left",
        },
        Property.MAIN_BRUSH_TIME_LEFT: {
            "method": "get_consumable",
            "key": "main_brush_work_time",
            "lifetime": 1000 * 3600,
            "lifetime_unit": "hours_left",
        },
        Property.TOTAL_CLEAN_COUNT: {
            "method": "get_clean_summary",
            "key": "clean_count",
            "index": 2,
        },
        Property.MAP_OBJ_NAME: {"method": "get_map", "index": 0, "polled": False},
    },
    actions=ModelActions(
        start_sweep=({"method": "app_start"},),
        stop_sweeping=({"method": "app_stop"},),
        return_home=({"method": "app_pause"}, {"method": "app_charge"}),
        pause_sweeping=({"method": "app_pause"},),
        continue_sweep=({"method": "app_start"},),
        identify=({"method": "find_me", "params": [""]},),
    ),
    status={
        3: StatusSlug.IDLE,
        5: StatusSlug.SWEEPING,
        6: StatusSlug.GO_CHARGING,
        8: StatusSlug.CHARGING,
        10: StatusSlug.PAUSED,
    },
    fan_speeds={"silent": 38, "basic": 60},
    protocol=MiioProtocol(),
)

_REPLIES = {
    "get_status": [
        {
            "state": 8,
            "error_code": 0,
            "battery": 100,
            "fan_power": 60,
            "clean_area": 31_650_000,
        }
    ],
    "get_consumable": [{"main_brush_work_time": 250 * 3600}],
    "get_clean_summary": [1398000, 10267872500, 390, [1, 2]],
    "get_map": ["map/1"],
}


_ACK_TIMEOUT = "user ack timeout"


def _connection(replies=None):
    replies = _REPLIES if replies is None else replies
    connection = MagicMock()
    connection.send = AsyncMock(
        side_effect=lambda method, _params=None: replies.get(method)
    )
    connection.get_properties = AsyncMock(return_value={})
    connection.call_action = AsyncMock(return_value=None)
    connection.set_property = AsyncMock(return_value=None)
    return connection


async def test_miio_state_sends_each_getter_once_and_converts_the_fields():
    connection = _connection()
    state = await MiioProtocol().async_read_state(connection, _MIIO_SPEC)
    assert state == {
        "status": 8,
        "fault": 0,
        "battery_level": 100,
        "fan_speed": 60,
        "cleaning_area": 31,
        "main_brush_life": 75,
        "main_brush_time_left": 750,
        "total_clean_count": 390,
    }
    sent = [call.args[0] for call in connection.send.await_args_list]
    assert sent == ["get_status", "get_consumable", "get_clean_summary"]
    connection.get_properties.assert_not_awaited()


async def test_miio_state_reads_an_object_reply_by_key_even_with_an_index():
    replies = {**_REPLIES, "get_clean_summary": {"clean_count": 3, "records": []}}
    state = await MiioProtocol().async_read_state(_connection(replies), _MIIO_SPEC)
    assert state["total_clean_count"] == 3


@pytest.mark.parametrize(
    ("status_reply", "expected"),
    [
        ([], None),
        ("unknown_method", None),
        ([{"state": [1]}], None),
        ([{"state": "starting"}], "starting"),
        ([{"state": 1.5}], 1.5),
        ([{}], None),
    ],
    ids=["empty", "string-reply", "nested", "string", "float", "missing"],
)
async def test_miio_state_tolerates_unexpected_replies(status_reply, expected):
    replies = {**_REPLIES, "get_status": status_reply}
    state = await MiioProtocol().async_read_state(_connection(replies), _MIIO_SPEC)
    assert state["status"] == expected


@pytest.mark.parametrize(
    ("work_time", "life", "hours"),
    [(0, 100, 1000), (2_000 * 3600, 0, 0), (999 * 3600 + 1, 0, 0)],
    ids=["new", "worn-out", "last-hour"],
)
async def test_miio_consumable_life_is_clamped(work_time, life, hours):
    replies = {**_REPLIES, "get_consumable": [{"main_brush_work_time": work_time}]}
    state = await MiioProtocol().async_read_state(_connection(replies), _MIIO_SPEC)
    assert (state["main_brush_life"], state["main_brush_time_left"]) == (life, hours)


async def test_miio_list_reply_without_index_or_with_an_index_out_of_range():
    spec_list = {
        Property.STATUS: {"method": "get_status"},
        Property.MAP_OBJ_NAME: {"method": "get_map", "index": 5},
    }
    connection = _connection()
    state = await MiioProtocol().async_read_properties(
        connection,
        _with_mapping(spec_list),
        [Property.STATUS, Property.MAP_OBJ_NAME],
    )
    assert state == {"status": None, "map_obj_name": None}


async def test_miio_reads_properties_on_demand_including_unpolled_ones():
    connection = _connection()
    values = await MiioProtocol().async_read_properties(
        connection,
        _MIIO_SPEC,
        [Property.MAP_OBJ_NAME, Property.BATTERY_LEVEL, Property.MOP_LIFE],
    )
    assert values == {"map_obj_name": "map/1", "battery_level": 100}


async def test_miio_write_sends_the_setter_with_the_value():
    connection = _connection()
    await MiioProtocol().async_write_property(
        connection, _MIIO_SPEC, Property.FAN_SPEED, value=38
    )
    connection.send.assert_awaited_once_with("set_custom_mode", [38])


@pytest.mark.parametrize(
    ("name", "message"),
    [
        (Property.BATTERY_LEVEL, "no command to write it"),
        (Property.MOP_LIFE, "Unknown property"),
    ],
)
async def test_miio_write_refuses_what_the_bindings_cannot_express(name, message):
    with pytest.raises(DeviceProtocolError, match=message):
        await MiioProtocol().async_write_property(
            _connection(), _MIIO_SPEC, name, value=1
        )


async def test_miio_action_steps_send_each_command_in_order():
    connection = _connection()
    steps = MiioProtocol().action_steps(connection, _MIIO_SPEC.actions.return_home)
    for step in steps:
        await step()
    assert [call.args for call in connection.send.await_args_list] == [
        ("app_pause", []),
        ("app_charge", []),
    ]


def test_protocols_refuse_an_action_of_the_other_kind():
    with pytest.raises(DeviceProtocolError, match="MIoT action on a miIO model"):
        MiioProtocol().action_steps(_connection(), {"siid": 2, "aiid": 1})
    with pytest.raises(DeviceProtocolError, match="miIO command on a MIoT model"):
        MiotProtocol().action_steps(_connection(), ({"method": "app_start"},))


async def test_miot_write_refuses_a_miio_binding_and_an_unknown_property():
    with pytest.raises(DeviceProtocolError, match="miIO binding on a MIoT model"):
        await MiotProtocol().async_write_property(
            _connection(), _MIIO_SPEC, Property.FAN_SPEED, value=1
        )
    with pytest.raises(DeviceProtocolError, match="Unknown property"):
        await MiotProtocol().async_write_property(
            _connection(), D109GL, Property.TASK_STATUS, value=1
        )


async def test_miot_action_step_calls_the_action():
    connection = _connection()
    (step,) = MiotProtocol().action_steps(connection, D109GL.actions.start_sweep)
    await step()
    connection.call_action.assert_awaited_once_with(ActionAddress(siid=2, aiid=1))


def _client(spec, connection):
    with patch("custom_components.xiaomi_vacuum.api.client.MiotClient") as cls:
        cls.return_value = connection
        return XiaomiVacuumApiClient("192.168.1.9", "0" * 32, spec)


async def test_client_delegates_to_the_miio_protocol():
    connection = _connection()
    client = _client(_MIIO_SPEC, connection)
    state = await client.async_get_state()
    assert state["status"] == 8
    await client.async_set_fan_speed("silent")
    connection.send.assert_any_await("set_custom_mode", [38])
    await client.async_locate()
    connection.send.assert_any_await("find_me", [""])
    connection.call_action.assert_not_awaited()


async def test_client_keeps_going_when_a_step_is_not_acked():
    """An ack timeout on the pause still lets the dock command go out."""
    connection = _connection()

    async def send(method, _params=None):
        if method == "app_pause":
            raise MiotAckTimeoutError(method, _ACK_TIMEOUT)
        return ["ok"]

    connection.send = AsyncMock(side_effect=send)
    await _client(_MIIO_SPEC, connection).async_return_home()
    assert [call.args[0] for call in connection.send.await_args_list] == [
        "app_pause",
        "app_charge",
    ]


async def test_client_turns_protocol_refusals_into_client_errors():
    client = _client(_MIIO_SPEC, _connection())
    with pytest.raises(XiaomiVacuumApiClientError, match="no command to write it"):
        await client.async_set_property(Property.BATTERY_LEVEL, value=1)
    with pytest.raises(XiaomiVacuumApiClientError, match="MIoT action on a miIO"):
        await client.async_run_action({"siid": 2, "aiid": 1})


async def test_client_refuses_custom_cleanings_on_a_miio_binding():
    spec = _with_mapping(
        {
            **_MIIO_SPEC.property_mapping,
            Property.USER_DEFINE_SWEEP_CONFIG: {"method": "get_custom"},
        }
    )
    client = _client(spec, _connection())
    with pytest.raises(XiaomiVacuumApiClientError, match="no custom cleanings"):
        await client.async_get_custom_cleanings()


@pytest.mark.parametrize("spec", list(MODELS.values()), ids=list(MODELS))
def test_registered_models_use_the_protocol_their_bindings_belong_to(spec):
    miio = isinstance(spec.protocol, MiioProtocol)
    assert all(
        is_miio_field(binding) == miio for binding in spec.property_mapping.values()
    )
    for field in ModelActions.__dataclass_fields__:
        action = getattr(spec.actions, field)
        if action is not None:
            assert is_miio_action(action) == miio, field


def test_the_synthetic_spec_uses_one_protocol_throughout():
    test_registered_models_use_the_protocol_their_bindings_belong_to(_MIIO_SPEC)


def _with_mapping(mapping):
    from dataclasses import replace

    return replace(_MIIO_SPEC, property_mapping=mapping)

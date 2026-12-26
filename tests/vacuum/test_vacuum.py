import json
from dataclasses import replace

import pytest
from homeassistant.components.vacuum.const import VacuumActivity
from xiaomi_vacuum_sdk import ActionAddress

from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.rooms import parse_room_segments
from custom_components.xiaomi_vacuum.spec import D109GL


@pytest.mark.parametrize(
    ("status_code", "expected"), list(D109GL.status_to_activity.items())
)
def test_status_to_activity_mapping(status_code, expected):
    assert isinstance(expected, VacuumActivity)


async def test_vacuum_activity_docked(hass, setup_integration):
    state = hass.states.get("vacuum.vacuum")
    assert state is not None
    # status:2 (Charging) -> DOCKED
    assert state.state == "docked"


async def test_vacuum_fan_speed(hass, setup_integration):
    state = hass.states.get("vacuum.vacuum")
    # fan_speed:2 -> "basic"
    assert state.attributes["fan_speed"] == "basic"


async def test_vacuum_extra_attributes(hass, setup_integration):
    state = hass.states.get("vacuum.vacuum")
    extras = state.attributes[DOMAIN]
    assert extras["status"] == "charging"
    assert extras["charging_state"] == "charging"
    assert extras["cleaning_area"] == 200


async def test_vacuum_activity_error_when_fault_active(hass, setup_integration):
    coord = setup_integration.runtime_data.coordinator
    # status:2 would be DOCKED, but an active fault must force ERROR
    coord.async_set_updated_data(replace(coord.data, status=2, fault=210009))
    await hass.async_block_till_done()
    state = hass.states.get("vacuum.vacuum")
    assert state.state == "error"


async def test_vacuum_break_status_without_fault_is_not_error(hass, setup_integration):
    coord = setup_integration.runtime_data.coordinator
    # status 19 (GoChargeBreak) with no active fault must NOT show error
    coord.async_set_updated_data(replace(coord.data, status=19, fault=0))
    await hass.async_block_till_done()
    state = hass.states.get("vacuum.vacuum")
    assert state.state == "returning"


async def test_vacuum_unknown_activity_when_no_status(hass, setup_integration):
    state = hass.states.get("vacuum.vacuum")
    # current parsed state has status=2, force a new state without it
    coord = setup_integration.runtime_data.coordinator
    coord.async_set_updated_data(replace(coord.data, status=None))
    await hass.async_block_till_done()
    state = hass.states.get("vacuum.vacuum")
    assert state.state in ("unknown", "unavailable")


async def test_vacuum_start_calls_api(hass, setup_integration, mock_miot_device):
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        "vacuum",
        "start",
        {"entity_id": "vacuum.vacuum"},
        blocking=True,
    )
    # default state is status:2 (docked) -> fresh start (siid 2, aiid 1)
    mock_miot_device.call_action.assert_any_call(ActionAddress(siid=2, aiid=1))


async def test_vacuum_start_patches_activity_to_cleaning(
    hass, setup_integration, mock_miot_device
):
    """The optimistic UI patch must report CLEANING immediately after start.

    Regression guard for the spec-derived status code: a hard-coded ``status=4``
    would break on any future model whose CLEANING representative isn't 4.
    """
    await hass.services.async_call(
        "vacuum",
        "start",
        {"entity_id": "vacuum.vacuum"},
        blocking=True,
    )
    state = hass.states.get("vacuum.vacuum")
    assert state.state == "cleaning"


# Anything that isn't "parked and idle" resumes (Continue Sweep, aiid 8) instead of
# restarting: active cleaning (4, 16, 17), pause (5, 18), mid-task break-offs
# (3, 19, 20) and -- crucially -- the completed-but-stranded states (6 GoCharging,
# 7 GoWash, 15 Error, 21) so a robot that finished and failed to dock is never sent
# on a full re-clean.
@pytest.mark.parametrize("status", [5, 19, 20, 3, 4, 16, 17, 18, 6, 7, 15, 21])
async def test_vacuum_start_resumes_unless_parked(
    hass, setup_integration, mock_miot_device, status
):
    coord = setup_integration.runtime_data.coordinator
    coord.async_set_updated_data(replace(coord.data, status=status, fault=0))
    await hass.async_block_till_done()
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        "vacuum", "start", {"entity_id": "vacuum.vacuum"}, blocking=True
    )
    mock_miot_device.call_action.assert_any_call(ActionAddress(siid=2, aiid=8))
    assert all(
        call.args[:2] != (2, 1) for call in mock_miot_device.call_action.call_args_list
    )


# 1 Idle, 2 Charging, 9 Charged -> parked/idle, so start begins a fresh clean
@pytest.mark.parametrize("status", [1, 2, 9])
async def test_vacuum_start_fresh_when_idle(
    hass, setup_integration, mock_miot_device, status
):
    coord = setup_integration.runtime_data.coordinator
    coord.async_set_updated_data(replace(coord.data, status=status, fault=0))
    await hass.async_block_till_done()
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        "vacuum", "start", {"entity_id": "vacuum.vacuum"}, blocking=True
    )
    mock_miot_device.call_action.assert_any_call(ActionAddress(siid=2, aiid=1))
    assert all(
        call.args[:2] != (2, 8) for call in mock_miot_device.call_action.call_args_list
    )


async def test_vacuum_stop_calls_api(hass, setup_integration, mock_miot_device):
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        "vacuum", "stop", {"entity_id": "vacuum.vacuum"}, blocking=True
    )
    assert mock_miot_device.call_action.called
    # Optimistic UI patch: stop reports IDLE immediately.
    state = hass.states.get("vacuum.vacuum")
    assert state.state == "idle"


async def test_vacuum_pause_calls_api(hass, setup_integration, mock_miot_device):
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        "vacuum", "pause", {"entity_id": "vacuum.vacuum"}, blocking=True
    )
    assert mock_miot_device.call_action.called
    # Optimistic UI patch: pause reports PAUSED immediately.
    state = hass.states.get("vacuum.vacuum")
    assert state.state == "paused"


async def test_vacuum_send_command_invokes_action(
    hass, setup_integration, mock_miot_device
):
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        "vacuum",
        "send_command",
        {"entity_id": "vacuum.vacuum", "command": "start_mop"},
        blocking=True,
    )
    # start_mop -> siid 2, aiid 5
    mock_miot_device.call_action.assert_any_call(ActionAddress(siid=2, aiid=5))


async def test_vacuum_send_command_rejects_params(hass, setup_integration):
    """User-supplied params must raise instead of being silently dropped."""
    from homeassistant.exceptions import ServiceValidationError

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "vacuum",
            "send_command",
            {
                "entity_id": "vacuum.vacuum",
                "command": "start_mop",
                "params": {"ignored": True},
            },
            blocking=True,
        )


async def test_vacuum_send_command_unknown_raises(hass, setup_integration):
    from homeassistant.exceptions import ServiceValidationError

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "vacuum",
            "send_command",
            {"entity_id": "vacuum.vacuum", "command": "does_not_exist"},
            blocking=True,
        )


async def test_vacuum_return_to_base(hass, setup_integration, mock_miot_device):
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        "vacuum", "return_to_base", {"entity_id": "vacuum.vacuum"}, blocking=True
    )
    assert mock_miot_device.call_action.called
    # Optimistic UI patch: return-home reports RETURNING immediately.
    state = hass.states.get("vacuum.vacuum")
    assert state.state == "returning"


async def test_vacuum_locate(hass, setup_integration, mock_miot_device):
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        "vacuum", "locate", {"entity_id": "vacuum.vacuum"}, blocking=True
    )
    assert mock_miot_device.call_action.called


async def test_vacuum_set_fan_speed(hass, setup_integration, mock_miot_device):
    mock_miot_device.set_property.reset_mock()
    await hass.services.async_call(
        "vacuum",
        "set_fan_speed",
        {"entity_id": "vacuum.vacuum", "fan_speed": "strong"},
        blocking=True,
    )
    assert mock_miot_device.set_property.called


async def test_parse_segments_with_rooms_dict(sample_room_info):
    segs = parse_room_segments(sample_room_info)
    assert len(segs) == 2
    assert {s.id for s in segs} == {"10", "28"}


def test_parse_segments_empty_returns_empty():
    assert parse_room_segments(None) == []
    assert parse_room_segments("") == []


def test_parse_segments_invalid_json_returns_empty():
    assert parse_room_segments("not json") == []


def test_parse_segments_list_payload():
    raw = json.dumps([{"id": 1, "name": "A"}, {"id": 2, "name": "B"}])
    segs = parse_room_segments(raw)
    assert len(segs) == 2


def test_parse_segments_skips_entries_missing_id_or_name():
    raw = json.dumps([{"id": 1}, {"name": "x"}, {"id": 3, "name": "C"}])
    segs = parse_room_segments(raw)
    assert len(segs) == 1
    assert segs[0].id == "3"


def test_parse_segments_alt_key_names():
    raw = json.dumps([{"roomId": 5, "roomName": "Bedroom"}])
    segs = parse_room_segments(raw)
    assert len(segs) == 1
    assert segs[0].id == "5"
    assert segs[0].name == "Bedroom"


def test_parse_segments_warns_when_all_entries_skipped():
    # Every room is missing a name -> no segments -> warning path.
    raw = json.dumps([{"id": 1}, {"id": 2}])
    assert parse_room_segments(raw) == []


def test_parse_segments_s20_table_format():
    """The S20+ emits room-info as a header+rows matrix under `room_attrs`."""
    raw = json.dumps(
        {
            "version": 2,
            "room_attrs": [
                [
                    "id",
                    "room_name",
                    "fan_level",
                    "water_level",
                    "clean_mode",
                    "clean_times",
                    "mop_mode",
                    "on",
                ],
                [3, "Living room", 4, 3, 1, 1, 0, False],
                [4, "Kitchen", 4, 3, 3, 1, 0, False],
                [5, "Hall", 4, 3, 3, 1, 0, True],
                # Unnamed room -> must be skipped (HA segments need a label).
                [6, "", 2, 1, 3, 1, 0, False],
            ],
        }
    )
    segs = parse_room_segments(raw)
    assert [(s.id, s.name) for s in segs] == [
        ("3", "Living room"),
        ("4", "Kitchen"),
        ("5", "Hall"),
    ]


def test_parse_segments_s20_table_format_skips_unnamed():
    raw = json.dumps(
        {
            "version": 2,
            "room_attrs": [
                ["id", "room_name"],
                [7, ""],
                [8, "  "],
            ],
        }
    )
    assert parse_room_segments(raw) == []


def test_parse_segments_room_attrs_without_header_row_is_noop():
    # A matrix whose first row isn't a string header shouldn't crash.
    raw = json.dumps({"room_attrs": [[1, 2, 3], [4, 5, 6]]})
    assert parse_room_segments(raw) == []


async def test_async_get_segments_via_entity(hass, setup_integration):
    coord = setup_integration.runtime_data.coordinator
    from custom_components.xiaomi_vacuum.vacuum import XiaomiVacuum

    entity = XiaomiVacuum(coordinator=coord)
    segs = await entity.async_get_segments()
    assert len(segs) == 2


async def test_async_get_segments_empty_while_offline_since_startup(
    hass, setup_integration
):
    """The get_segments websocket path must not crash when data is None."""
    coord = setup_integration.runtime_data.coordinator
    from custom_components.xiaomi_vacuum.vacuum import XiaomiVacuum

    entity = XiaomiVacuum(coordinator=coord)
    coord.data = None
    assert await entity.async_get_segments() == []


async def test_async_clean_segments_via_entity(
    hass, setup_integration, mock_miot_device
):
    mock_miot_device.call_action.reset_mock()
    coord = setup_integration.runtime_data.coordinator
    from custom_components.xiaomi_vacuum.vacuum import XiaomiVacuum

    entity = XiaomiVacuum(coordinator=coord)
    entity.hass = hass
    await entity.async_clean_segments(["10", "28"])
    assert mock_miot_device.call_action.called


async def test_clean_zone_service_starts_zone_sweep(
    hass, setup_integration, mock_miot_device
):
    mock_miot_device.call_action.reset_mock()
    mock_miot_device.set_property.reset_mock()
    await hass.services.async_call(
        DOMAIN,
        "clean_zone",
        {"entity_id": "vacuum.vacuum", "zones": [[890, 750, 260, 250]], "repeats": 1},
        blocking=True,
    )
    mock_miot_device.set_property.assert_called_once()
    address, payload = mock_miot_device.call_action.call_args.args
    assert address == ActionAddress(siid=2, aiid=37)
    assert json.loads(payload[0]["value"]) == [
        {"blocks_region": [260, 750, 260, 250, 890, 250, 890, 750], "blocks_attr": 0}
    ]
    assert hass.states.get("vacuum.vacuum").state == "cleaning"


@pytest.mark.parametrize(
    ("service_data", "translation_key"),
    [
        ({"zones": [[0, 0, 0, 100]]}, "zone_empty"),
        ({"zones": [[0, 0, 100, 100]], "repeats": 4}, "zone_repeats_unsupported"),
    ],
)
async def test_clean_zone_service_rejects_invalid_input(
    hass, setup_integration, mock_miot_device, service_data, translation_key
):
    from homeassistant.exceptions import ServiceValidationError

    mock_miot_device.call_action.reset_mock()
    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN,
            "clean_zone",
            {"entity_id": "vacuum.vacuum", **service_data},
            blocking=True,
        )
    assert error.value.translation_key == translation_key
    mock_miot_device.call_action.assert_not_called()


async def test_clean_zone_service_s40_pro_payload(
    hass, setup_integration_ov71, mock_miot_device_ov71
):
    """S40 Pro sends the shared X20 Max rectangle payload at action 2/37."""
    mock_miot_device_ov71.call_action.reset_mock()
    mock_miot_device_ov71.set_property.reset_mock()
    entity_id = hass.states.async_entity_ids("vacuum")[0]
    await hass.services.async_call(
        DOMAIN,
        "clean_zone",
        {"entity_id": entity_id, "zones": [[890, 750, 260, 250]], "repeats": 1},
        blocking=True,
    )
    mock_miot_device_ov71.set_property.assert_called_once()
    address, payload = mock_miot_device_ov71.call_action.call_args.args
    assert address == ActionAddress(siid=2, aiid=37)
    assert json.loads(payload[0]["value"]) == [
        {"blocks_region": [260, 750, 260, 250, 890, 250, 890, 750], "blocks_attr": 0}
    ]


@pytest.mark.parametrize(("command", "aiid"), [("enter", 28), ("exit", 29)])
async def test_remote_control_service_switches_the_mode(
    hass, setup_integration, mock_miot_device, command, aiid
):
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        DOMAIN,
        "remote_control",
        {"entity_id": "vacuum.vacuum", "command": command},
        blocking=True,
    )
    mock_miot_device.call_action.assert_called_once_with(
        ActionAddress(siid=2, aiid=aiid)
    )


@pytest.mark.parametrize(
    ("command", "code"),
    [
        ("press_up", 1),
        ("lift_up", 2),
        ("press_left", 3),
        ("lift_left", 4),
        ("press_right", 5),
        ("lift_right", 6),
    ],
)
async def test_remote_control_service_sends_the_button_code(
    hass, setup_integration, mock_miot_device, command, code
):
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        DOMAIN,
        "remote_control",
        {"entity_id": "vacuum.vacuum", "command": command},
        blocking=True,
    )
    mock_miot_device.call_action.assert_called_once_with(
        ActionAddress(siid=2, aiid=26), [{"piid": 39, "value": code}]
    )


async def test_remote_control_service_rejects_an_unknown_command(
    hass, setup_integration, mock_miot_device
):
    from homeassistant.exceptions import ServiceValidationError

    mock_miot_device.call_action.reset_mock()
    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN,
            "remote_control",
            {"entity_id": "vacuum.vacuum", "command": "press_down"},
            blocking=True,
        )
    assert error.value.translation_key == "unknown_remote_command"
    mock_miot_device.call_action.assert_not_called()


async def test_remote_control_service_s40_pro_inherits_the_x20_max_actions(
    hass, setup_integration_ov71, mock_miot_device_ov71
):
    mock_miot_device_ov71.call_action.reset_mock()
    entity_id = hass.states.async_entity_ids("vacuum")[0]
    await hass.services.async_call(
        DOMAIN,
        "remote_control",
        {"entity_id": entity_id, "command": "press_up"},
        blocking=True,
    )
    mock_miot_device_ov71.call_action.assert_called_once_with(
        ActionAddress(siid=2, aiid=26), [{"piid": 39, "value": 1}]
    )


async def test_remote_control_service_unsupported_model(
    hass, setup_integration_b108, mock_miot_device_b108
):
    from homeassistant.exceptions import ServiceValidationError

    entity_id = hass.states.async_entity_ids("vacuum")[0]
    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN,
            "remote_control",
            {"entity_id": entity_id, "command": "enter"},
            blocking=True,
        )
    assert error.value.translation_key == "remote_control_unsupported"
    mock_miot_device_b108.call_action.assert_not_called()


async def test_clean_zone_service_unsupported_model(
    hass, setup_integration_b108, mock_miot_device_b108
):
    from homeassistant.exceptions import ServiceValidationError

    entity_id = hass.states.async_entity_ids("vacuum")[0]
    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN,
            "clean_zone",
            {"entity_id": entity_id, "zones": [[0, 0, 100, 100]]},
            blocking=True,
        )
    assert error.value.translation_key == "zone_cleaning_unsupported"
    mock_miot_device_b108.call_action.assert_not_called()


_CUSTOM_CLEANINGS_CONFIG = json.dumps(
    {
        "user_labels": [
            {"id": 836314484, "name": "Afternoon cleaning"},
            {"id": 131206493, "name": "Litter box"},
        ]
    }
)


def _serve_custom_cleanings(mock_miot_device, config):
    poll = mock_miot_device.get_properties.side_effect

    def get_properties(mapping, **kwargs):
        if "config" in mapping:
            return {"config": config}
        return poll(mapping, **kwargs)

    mock_miot_device.get_properties.side_effect = get_properties


async def test_start_custom_cleaning_service_starts_matching_cleaning(
    hass, setup_integration, mock_miot_device
):
    _serve_custom_cleanings(mock_miot_device, _CUSTOM_CLEANINGS_CONFIG)
    mock_miot_device.call_action.reset_mock()
    await hass.services.async_call(
        DOMAIN,
        "start_custom_cleaning",
        {"entity_id": "vacuum.vacuum", "name": "litter BOX"},
        blocking=True,
    )
    mock_miot_device.call_action.assert_called_once_with(
        ActionAddress(siid=2, aiid=42), [{"piid": 43, "value": 131206493}]
    )
    assert hass.states.get("vacuum.vacuum").state == "cleaning"


@pytest.mark.parametrize(
    ("config", "available"),
    [
        (_CUSTOM_CLEANINGS_CONFIG, "Afternoon cleaning, Litter box"),
        ('{"user_labels":[]}', "-"),
    ],
)
async def test_start_custom_cleaning_service_rejects_unknown_name(
    hass, setup_integration, mock_miot_device, config, available
):
    from homeassistant.exceptions import ServiceValidationError

    _serve_custom_cleanings(mock_miot_device, config)
    mock_miot_device.call_action.reset_mock()
    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN,
            "start_custom_cleaning",
            {"entity_id": "vacuum.vacuum", "name": "Kitchen"},
            blocking=True,
        )
    assert error.value.translation_key == "custom_cleaning_not_found"
    assert error.value.translation_placeholders == {
        "name": "Kitchen",
        "available": available,
    }
    mock_miot_device.call_action.assert_not_called()


async def test_start_custom_cleaning_service_unsupported_model(
    hass, setup_integration_b108, mock_miot_device_b108
):
    from homeassistant.exceptions import ServiceValidationError

    entity_id = hass.states.async_entity_ids("vacuum")[0]
    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN,
            "start_custom_cleaning",
            {"entity_id": entity_id, "name": "Litter box"},
            blocking=True,
        )
    assert error.value.translation_key == "custom_cleaning_unsupported"
    mock_miot_device_b108.call_action.assert_not_called()

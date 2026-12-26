from dataclasses import fields

import pytest

from custom_components.xiaomi_vacuum.api.parsers import parse_state
from custom_components.xiaomi_vacuum.models import StationStatus, VacuumState
from custom_components.xiaomi_vacuum.spec import (
    B108GL,
    C102GL,
    D109GL,
    OV71GL,
    Property,
)

#: Properties read to work out others, or on demand.
_WITHOUT_A_FIELD = {Property.FAULT_IDS, Property.USER_DEFINE_SWEEP_CONFIG}


def test_every_property_has_a_field():
    names = {field.name for field in fields(VacuumState)}
    assert {str(name) for name in Property} - _WITHOUT_A_FIELD <= names


def test_every_field_is_read():
    """A field that the parser forgets would leave its entity unknown forever."""
    values = dict.fromkeys(Property, 1) | {
        "fault_ids": '{"fault": [7]}',
        "room_information": "rooms",
        "map_obj_name": "name",
        "station_status": '{"mode": 3}',
    }
    state = parse_state(values, D109GL)
    unread = {f.name for f in fields(state) if getattr(state, f.name) is None}
    assert unread == {"reported_fault"}


def test_what_the_vacuum_leaves_out_is_unknown():
    assert parse_state({}, D109GL) == VacuumState()


@pytest.mark.parametrize("value", ["soon", [1], None])
def test_a_value_of_another_type_is_unknown(value):
    state = parse_state({"battery_level": value, "volume": 30}, D109GL)
    assert state.battery_level is None
    assert state.volume == 30


@pytest.mark.parametrize(("value", "expected"), [(0, False), (1, True), (True, True)])
def test_a_flag_comes_as_a_number_too(value, expected):
    assert parse_state({"mop_status": value}, C102GL).mop_status is expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('{"index":123,"obj_name":"a/b/c"}', "a/b/c"),
        ('{"object_name":"1/2/map.bin","md5":"abc"}', "1/2/map.bin"),
        ('{"md5":"abc"}', '{"md5":"abc"}'),
        ("plain/string", "plain/string"),
        ("", None),
        (None, None),
    ],
)
def test_the_name_of_the_map_leaves_its_envelope(raw, expected):
    assert parse_state({"map_obj_name": raw}, D109GL).map_obj_name == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            '{"mode": 3, "runtime": 5, "total_time": 60}',
            StationStatus(mode=3, runtime=5, total_time=60),
        ),
        ('{"mode": true, "runtime": "5"}', StationStatus(None, None, None)),
        ("[1]", None),
        ("not json", None),
        (None, None),
    ],
)
def test_the_status_of_the_dock(raw, expected):
    assert parse_state({"station_status": raw}, D109GL).station_status == expected


@pytest.mark.parametrize(
    ("raw", "codes", "fault"),
    [
        ('{"ts": 1, "fault": [0]}', (), 0),
        # A healthy S40 Pro publishes an empty list rather than ``[0]``.
        ('{"ts": 1789918756, "fault": []}', (), 0),
        ('{"ts": 1, "fault": [210009]}', (210009,), 210009),
        # The S40 Pro has no sewage tank, so 100027 is never a real fault.
        ('{"ts": 1, "fault": [100027]}', (100027,), 0),
        ('{"ts": 1, "fault": [100027, 210009]}', (100027, 210009), 210009),
        # A real fault wins over the water tank that was taken out.
        ('{"ts": 1, "fault": [210020, 210009]}', (210020, 210009), 210009),
        ('{"ts": 1, "fault": [210020]}', (210020,), 210020),
        ('{"ts": 1, "fault": ["7"]}', None, None),
        ('{"ts": 1, "fault": 7}', None, None),
        ("[1, 2, 3]", None, None),
        ("not json", None, None),
        (None, None, None),
    ],
)
def test_the_fault_of_a_list(raw, codes, fault):
    state = parse_state({"fault_ids": raw}, OV71GL)
    assert (state.raw_fault_codes, state.fault) == (codes, fault)


@pytest.mark.parametrize(
    ("raw", "codes", "fault"),
    [(0, (), 0), (210009, (210009,), 210009), (-1, None, None), (None, None, None)],
)
def test_the_fault_of_a_plain_code(raw, codes, fault):
    state = parse_state({"fault": raw}, B108GL)
    assert (state.raw_fault_codes, state.fault) == (codes, fault)

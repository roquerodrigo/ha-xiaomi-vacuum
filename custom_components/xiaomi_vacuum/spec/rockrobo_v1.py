"""
Spec for the Xiaomi Mi Robot Vacuum (first generation) — ``rockrobo.vacuum.v1``.

Source: no miot-spec. This Roborock-built vacuum (SDJQR02RR) predates MIoT
and takes named miIO commands over the same encrypted UDP transport, so every
binding below is a :class:`~.addresses.MiioFieldBinding` or a tuple of
:class:`~.addresses.MiioCommand` instead of a SIID/PIID/AIID address. The
command names, reply shapes, status and fault codes are the Roborock miIO
protocol as python-miio drives this model.

The spec uses :class:`~.device_protocol.MiioProtocol`. A physical unit on
firmware 3.5.8_004028, paired with the Europe cloud, answered this
integration on 13 December 2026, with the token the Xiaomi cloud lists for it:

- ``get_status``: state 8 (charging) on the dock, battery 100, fan power 100
- fan power, read while Mi Home switched its cleanup mode: Silent 38,
  Standard 60, Turbo 75, MAX 100, the table ``fan_speeds`` keeps. Older
  firmware may use other values; they show no fan speed
- ``get_consumable``: seconds of use, shown against lifetimes of 300 h (main
  brush), 200 h (side brush), 150 h (filter) and 30 h (sensors), which give
  the hours left Mi Home shows
- ``get_clean_summary``: a list, 390 cleanings, 10,267.87 m² and 711,672 s
  in total

How it differs from the MIoT models:

- return to dock pauses first, then sends ``app_charge``: the sequence
  python-miio sends for this model alone
- resume is ``app_start``, which continues a paused job
- no rooms, no zone cleaning, no mop, no dock settings: ``room_cleaning`` stays
  None and nothing else is mapped
- the map is a Roborock ``rr`` blob: ``get_map_v1`` uploads it and returns its
  object name, ``/home/getmapfileurl`` resolves the download
- no fault event in the cloud message feed is known, so no fault history
- the area values are mm² and the cleaning totals seconds; the bindings divide
  them into m² and minutes
"""

from typing import TYPE_CHECKING

from .device_protocol import MiioProtocol
from .map_format import RoborockMapFormat
from .model_actions import ModelActions
from .model_spec import ModelSpec
from .property import Property
from .status_slug import StatusSlug

if TYPE_CHECKING:
    from .addresses import MiioParamSource, PropertyBinding

_MAIN_BRUSH_LIFETIME = 300 * 3600
_SIDE_BRUSH_LIFETIME = 200 * 3600
_FILTER_LIFETIME = 150 * 3600
_SENSOR_DIRTY_LIFETIME = 30 * 3600
_SQUARE_MILLIMETERS_PER_SQUARE_METER = 1_000_000
_SECONDS_PER_MINUTE = 60

_AREA_DECIMALS = 2

# get_clean_summary lists the clean record ids, newest first.
_LAST_RECORD: MiioParamSource = {
    "method": "get_clean_summary",
    "key": "records",
    "index": 3,
}

_PROPERTY_MAPPING: dict[Property, PropertyBinding] = {
    Property.STATUS: {"method": "get_status", "key": "state"},
    # Plain fault code; 0 == healthy.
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
        "divisor": _SQUARE_MILLIMETERS_PER_SQUARE_METER,
        "decimals": _AREA_DECIMALS,
    },
    Property.CLEANING_TIME: {"method": "get_status", "key": "clean_time"},
    Property.LAST_CLEAN_START: {
        "method": "get_clean_record",
        "params_from": _LAST_RECORD,
        "key": "begin",
        "index": 0,
        "optional": True,
    },
    Property.LAST_CLEAN_END: {
        "method": "get_clean_record",
        "params_from": _LAST_RECORD,
        "key": "end",
        "index": 1,
        "optional": True,
    },
    Property.LAST_CLEAN_DURATION: {
        "method": "get_clean_record",
        "params_from": _LAST_RECORD,
        "key": "duration",
        "index": 2,
        "optional": True,
    },
    Property.LAST_CLEAN_AREA: {
        "method": "get_clean_record",
        "params_from": _LAST_RECORD,
        "key": "area",
        "index": 3,
        "divisor": _SQUARE_MILLIMETERS_PER_SQUARE_METER,
        "decimals": _AREA_DECIMALS,
        "optional": True,
    },
    Property.MAIN_BRUSH_LIFE: {
        "method": "get_consumable",
        "key": "main_brush_work_time",
        "lifetime": _MAIN_BRUSH_LIFETIME,
        "lifetime_unit": "percent_left",
    },
    Property.MAIN_BRUSH_TIME_LEFT: {
        "method": "get_consumable",
        "key": "main_brush_work_time",
        "lifetime": _MAIN_BRUSH_LIFETIME,
        "lifetime_unit": "hours_left",
    },
    Property.SIDE_BRUSH_LIFE: {
        "method": "get_consumable",
        "key": "side_brush_work_time",
        "lifetime": _SIDE_BRUSH_LIFETIME,
        "lifetime_unit": "percent_left",
    },
    Property.SIDE_BRUSH_TIME_LEFT: {
        "method": "get_consumable",
        "key": "side_brush_work_time",
        "lifetime": _SIDE_BRUSH_LIFETIME,
        "lifetime_unit": "hours_left",
    },
    Property.FILTER_LIFE: {
        "method": "get_consumable",
        "key": "filter_work_time",
        "lifetime": _FILTER_LIFETIME,
        "lifetime_unit": "percent_left",
    },
    Property.FILTER_TIME_LEFT: {
        "method": "get_consumable",
        "key": "filter_work_time",
        "lifetime": _FILTER_LIFETIME,
        "lifetime_unit": "hours_left",
    },
    Property.SENSOR_DIRTY_TIME_LEFT: {
        "method": "get_consumable",
        "key": "sensor_dirty_time",
        "lifetime": _SENSOR_DIRTY_LIFETIME,
        "lifetime_unit": "hours_left",
    },
    # The summary is a [time, area, count, record ids] list on early firmware
    # and an object with the same fields on later ones.
    Property.TOTAL_CLEAN_TIME: {
        "method": "get_clean_summary",
        "key": "clean_time",
        "index": 0,
        "divisor": _SECONDS_PER_MINUTE,
    },
    Property.TOTAL_CLEAN_AREA: {
        "method": "get_clean_summary",
        "key": "clean_area",
        "index": 1,
        "divisor": _SQUARE_MILLIMETERS_PER_SQUARE_METER,
        "decimals": _AREA_DECIMALS,
    },
    Property.TOTAL_CLEAN_COUNT: {
        "method": "get_clean_summary",
        "key": "clean_count",
        "index": 2,
    },
    # Uploads the current map and names it, or answers "retry".
    Property.MAP_OBJ_NAME: {"method": "get_map_v1", "index": 0, "optional": True},
}

_ACTIONS = ModelActions(
    start_sweep=({"method": "app_start"},),
    stop_sweeping=({"method": "app_stop"},),
    return_home=({"method": "app_pause"}, {"method": "app_charge"}),
    pause_sweeping=({"method": "app_pause"},),
    continue_sweep=({"method": "app_start"},),
    identify=({"method": "find_me", "params": [""]},),
    reset_main_brush=(
        {"method": "reset_consumable", "params": ["main_brush_work_time"]},
    ),
    reset_side_brush=(
        {"method": "reset_consumable", "params": ["side_brush_work_time"]},
    ),
    reset_filter=({"method": "reset_consumable", "params": ["filter_work_time"]},),
    reset_sensor_dirty=(
        {"method": "reset_consumable", "params": ["sensor_dirty_time"]},
    ),
)

# Idle comes first: it is the code an optimistic idle update reports.
_STATUS: dict[int, StatusSlug] = {
    3: StatusSlug.IDLE,
    1: StatusSlug.IDLE,  # Starting
    2: StatusSlug.IDLE,  # Charger disconnected
    4: StatusSlug.REMOTE,  # Remote control
    5: StatusSlug.SWEEPING,
    6: StatusSlug.GO_CHARGING,
    7: StatusSlug.REMOTE,  # Manual mode
    8: StatusSlug.CHARGING,
    9: StatusSlug.ERROR,  # Charging problem
    10: StatusSlug.PAUSED,
    11: StatusSlug.SWEEPING,  # Spot cleaning
    12: StatusSlug.ERROR,
    13: StatusSlug.IDLE,  # Shutting down
    14: StatusSlug.UPDATING,
    15: StatusSlug.GO_CHARGING,  # Docking
    16: StatusSlug.REMOTE,  # Going to target
    17: StatusSlug.SWEEPING,  # Zoned cleaning
    100: StatusSlug.CHARGED,
}

ROCKROBO_V1 = ModelSpec(
    model="rockrobo.vacuum.v1",
    name="Xiaomi Mi Robot Vacuum",
    property_mapping=_PROPERTY_MAPPING,
    actions=_ACTIONS,
    status=_STATUS,
    fan_speeds={"silent": 38, "basic": 60, "strong": 75, "full_speed": 100},
    protocol=MiioProtocol(),
    map_format=RoborockMapFormat(),
)

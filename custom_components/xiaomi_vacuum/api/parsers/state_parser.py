"""Parser of a poll."""

import json
from typing import TYPE_CHECKING

from ...models import StationStatus, VacuumState

if TYPE_CHECKING:
    from collections.abc import Mapping

    from xiaomi_vacuum_sdk import PropertyValue

    from ...models import JsonValue
    from ...spec import ModelSpec


def parse_state(values: Mapping[str, PropertyValue], spec: ModelSpec) -> VacuumState:
    """
    Return the state of a poll, whose values come by name of property.

    A value of another type than the property has counts as not reported, so one
    odd property does not take the others down.
    """

    def number(name: str) -> int | None:
        value = values.get(name)
        return int(value) if isinstance(value, int | float) else None

    def measure(name: str) -> float | None:
        value = values.get(name)
        return value if isinstance(value, int | float) else None

    def flag(name: str) -> bool | None:
        # Models publish a flag as a bool or as 0 and 1.
        value = values.get(name)
        return bool(value) if isinstance(value, int) else None

    def text(name: str) -> str | None:
        value = values.get(name)
        return value if isinstance(value, str) else None

    fault_codes = spec.raw_fault_codes(values)
    return VacuumState(
        status=number("status"),
        task_status=number("task_status"),
        fault=spec.primary_fault_code(fault_codes),
        raw_fault_codes=fault_codes,
        station_status=_parse_station_status(text("station_status")),
        sweep_mop_type=number("sweep_mop_type"),
        cleaning_area=measure("cleaning_area"),
        cleaning_time=number("cleaning_time"),
        clean_times=number("clean_times"),
        fan_speed=number("fan_speed"),
        mop_water_level=number("mop_water_level"),
        mop_status=flag("mop_status"),
        room_information=text("room_information"),
        last_clean_time=number("last_clean_time"),
        last_clean_area=measure("last_clean_area"),
        last_clean_duration=number("last_clean_duration"),
        last_clean_start=number("last_clean_start"),
        last_clean_end=number("last_clean_end"),
        map_obj_name=_parse_map_name(text("map_obj_name")),
        sweep_route=number("sweep_route"),
        obstacle_avoidance_strategy=number("obstacle_avoidance_strategy"),
        battery_level=number("battery_level"),
        charging_state=number("charging_state"),
        mop_life=number("mop_life"),
        main_brush_life=number("main_brush_life"),
        side_brush_life=number("side_brush_life"),
        filter_life=number("filter_life"),
        main_brush_time_left=number("main_brush_time_left"),
        side_brush_time_left=number("side_brush_time_left"),
        filter_time_left=number("filter_time_left"),
        mop_time_left=number("mop_time_left"),
        sensor_dirty_time_left=number("sensor_dirty_time_left"),
        drying_time_left=number("drying_time_left"),
        total_clean_time=number("total_clean_time"),
        total_clean_count=number("total_clean_count"),
        total_clean_area=measure("total_clean_area"),
        child_lock=flag("child_lock"),
        carpet_boost=flag("carpet_boost"),
        resume_after_charge=flag("resume_after_charge"),
        do_not_disturb=flag("do_not_disturb"),
        volume=number("volume"),
        mop_wash=flag("mop_wash"),
        mop_wash_frequency=number("mop_wash_frequency"),
        mop_wash_area_interval=number("mop_wash_area_interval"),
        mop_wash_time_interval=number("mop_wash_time_interval"),
        mop_drying_time=number("mop_drying_time"),
        auto_dust_collection=flag("auto_dust_collection"),
        auto_mop_drying=flag("auto_mop_drying"),
        mop_wash_water_mode=number("mop_wash_water_mode"),
        mop_wash_temperature=number("mop_wash_temperature"),
        dust_collection_frequency=number("dust_collection_frequency"),
        carpet_cleaning_method=number("carpet_cleaning_method"),
    )


def _parse_json(raw: str | None) -> JsonValue:
    """Return the document, or ``None`` when the text is not one."""
    if not raw:
        return None
    try:
        document: JsonValue = json.loads(raw)
    except ValueError:
        return None
    return document


def _parse_station_status(raw: str | None) -> StationStatus | None:
    """Return ``{"mode": ..., "runtime": ..., "total_time": ...}``."""
    payload = _parse_json(raw)
    if not isinstance(payload, dict):
        return None

    def counter(name: str) -> int | None:
        value = payload.get(name)
        return value if type(value) is int else None

    return StationStatus(
        mode=counter("mode"),
        runtime=counter("runtime"),
        total_time=counter("total_time"),
    )


def _parse_map_name(raw: str | None) -> str | None:
    """Return the name of the map in the cloud, alone or in a JSON envelope."""
    # "retry": a Roborock-built vacuum has not uploaded its map yet.
    if not raw or raw == "retry":
        return None
    payload = _parse_json(raw)
    # Dreame-built models call the key "object_name".
    if isinstance(payload, dict) and (
        name := payload.get("obj_name") or payload.get("object_name")
    ):
        return str(name)
    return raw

"""What the vacuum reported in a poll."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .reported_fault import ReportedFault
    from .station_status import StationStatus


@dataclass(frozen=True, slots=True)
class VacuumState:
    """
    State of the vacuum, one field for each ``Property`` that an entity reads.

    A field has the name of its property. It is ``None`` when the model does not
    publish the property, or the vacuum left it out of the answer.

    ``fault`` is the code of the active fault, 0 when the vacuum is healthy, and
    ``raw_fault_codes`` every code it reported. ``reported_fault`` is the one the
    sensors show: a new fault gets there once its text was looked up.
    """

    status: int | None = None
    task_status: int | None = None
    fault: int | None = None
    raw_fault_codes: tuple[int, ...] | None = None
    reported_fault: ReportedFault | None = None
    station_status: StationStatus | None = None
    sweep_mop_type: int | None = None
    cleaning_area: float | None = None
    cleaning_time: int | None = None
    clean_times: int | None = None
    fan_speed: int | None = None
    mop_water_level: int | None = None
    mop_status: bool | None = None
    room_information: str | None = None
    last_clean_time: int | None = None
    last_clean_area: float | None = None
    last_clean_duration: int | None = None
    last_clean_start: int | None = None
    last_clean_end: int | None = None
    map_obj_name: str | None = None
    sweep_route: int | None = None
    obstacle_avoidance_strategy: int | None = None
    battery_level: int | None = None
    charging_state: int | None = None
    mop_life: int | None = None
    main_brush_life: int | None = None
    side_brush_life: int | None = None
    filter_life: int | None = None
    main_brush_time_left: int | None = None
    side_brush_time_left: int | None = None
    filter_time_left: int | None = None
    mop_time_left: int | None = None
    sensor_dirty_time_left: int | None = None
    drying_time_left: int | None = None
    total_clean_time: int | None = None
    total_clean_count: int | None = None
    total_clean_area: float | None = None
    child_lock: bool | None = None
    carpet_boost: bool | None = None
    resume_after_charge: bool | None = None
    do_not_disturb: bool | None = None
    volume: int | None = None
    mop_wash: bool | None = None
    mop_wash_frequency: int | None = None
    mop_wash_area_interval: int | None = None
    mop_wash_time_interval: int | None = None
    mop_drying_time: int | None = None
    auto_dust_collection: bool | None = None
    auto_mop_drying: bool | None = None
    mop_wash_water_mode: int | None = None
    mop_wash_temperature: int | None = None
    dust_collection_frequency: int | None = None
    carpet_cleaning_method: int | None = None

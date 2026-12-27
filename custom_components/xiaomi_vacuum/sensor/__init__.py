"""Sensor platform for xiaomi_vacuum."""

from typing import TYPE_CHECKING

from ..spec import EntityKey
from .battery import XiaomiVacuumBatterySensor
from .cleaning_area import XiaomiVacuumCleaningAreaSensor
from .cleaning_time import XiaomiVacuumCleaningTimeSensor
from .current_map import XiaomiVacuumCurrentMapSensor
from .drying_time_left import XiaomiVacuumDryingTimeLeftSensor
from .error import XiaomiVacuumErrorSensor
from .error_code import XiaomiVacuumErrorCodeSensor
from .filter_life import XiaomiVacuumFilterLifeSensor
from .filter_time_left import XiaomiVacuumFilterTimeLeftSensor
from .last_clean_area import XiaomiVacuumLastCleanAreaSensor
from .last_clean_duration import XiaomiVacuumLastCleanDurationSensor
from .last_clean_end import XiaomiVacuumLastCleanEndSensor
from .last_clean_start import XiaomiVacuumLastCleanStartSensor
from .last_fault import XiaomiVacuumLastFaultSensor
from .main_brush_life import XiaomiVacuumMainBrushLifeSensor
from .main_brush_time_left import XiaomiVacuumMainBrushTimeLeftSensor
from .mop_life import XiaomiVacuumMopLifeSensor
from .mop_time_left import XiaomiVacuumMopTimeLeftSensor
from .sensor_dirty_time_left import XiaomiVacuumSensorDirtyTimeLeftSensor
from .side_brush_life import XiaomiVacuumSideBrushLifeSensor
from .side_brush_time_left import XiaomiVacuumSideBrushTimeLeftSensor
from .station_status import XiaomiVacuumStationStatusSensor
from .status import XiaomiVacuumStatusSensor
from .total_clean_area import XiaomiVacuumTotalCleanAreaSensor
from .total_clean_count import XiaomiVacuumTotalCleanCountSensor
from .total_clean_time import XiaomiVacuumTotalCleanTimeSensor

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..entities import XiaomiVacuumEntity
    from ..models import XiaomiVacuumConfigEntry

__all__ = [
    "XiaomiVacuumBatterySensor",
    "XiaomiVacuumCleaningAreaSensor",
    "XiaomiVacuumCleaningTimeSensor",
    "XiaomiVacuumCurrentMapSensor",
    "XiaomiVacuumDryingTimeLeftSensor",
    "XiaomiVacuumErrorCodeSensor",
    "XiaomiVacuumErrorSensor",
    "XiaomiVacuumFilterLifeSensor",
    "XiaomiVacuumFilterTimeLeftSensor",
    "XiaomiVacuumLastCleanAreaSensor",
    "XiaomiVacuumLastCleanDurationSensor",
    "XiaomiVacuumLastCleanEndSensor",
    "XiaomiVacuumLastCleanStartSensor",
    "XiaomiVacuumLastFaultSensor",
    "XiaomiVacuumMainBrushLifeSensor",
    "XiaomiVacuumMainBrushTimeLeftSensor",
    "XiaomiVacuumMopLifeSensor",
    "XiaomiVacuumMopTimeLeftSensor",
    "XiaomiVacuumSensorDirtyTimeLeftSensor",
    "XiaomiVacuumSideBrushLifeSensor",
    "XiaomiVacuumSideBrushTimeLeftSensor",
    "XiaomiVacuumStationStatusSensor",
    "XiaomiVacuumStatusSensor",
    "XiaomiVacuumTotalCleanAreaSensor",
    "XiaomiVacuumTotalCleanCountSensor",
    "XiaomiVacuumTotalCleanTimeSensor",
]

_SENSOR_CLASSES: dict[EntityKey, type[XiaomiVacuumEntity]] = {
    EntityKey.BATTERY_SENSOR: XiaomiVacuumBatterySensor,
    EntityKey.STATUS_SENSOR: XiaomiVacuumStatusSensor,
    EntityKey.ERROR_SENSOR: XiaomiVacuumErrorSensor,
    EntityKey.ERROR_CODE_SENSOR: XiaomiVacuumErrorCodeSensor,
    EntityKey.LAST_FAULT_SENSOR: XiaomiVacuumLastFaultSensor,
    EntityKey.STATION_STATUS_SENSOR: XiaomiVacuumStationStatusSensor,
    EntityKey.MOP_LIFE_SENSOR: XiaomiVacuumMopLifeSensor,
    EntityKey.MAIN_BRUSH_LIFE_SENSOR: XiaomiVacuumMainBrushLifeSensor,
    EntityKey.SIDE_BRUSH_LIFE_SENSOR: XiaomiVacuumSideBrushLifeSensor,
    EntityKey.FILTER_LIFE_SENSOR: XiaomiVacuumFilterLifeSensor,
    EntityKey.DRYING_TIME_LEFT_SENSOR: XiaomiVacuumDryingTimeLeftSensor,
    EntityKey.FILTER_TIME_LEFT_SENSOR: XiaomiVacuumFilterTimeLeftSensor,
    EntityKey.MAIN_BRUSH_TIME_LEFT_SENSOR: XiaomiVacuumMainBrushTimeLeftSensor,
    EntityKey.MOP_TIME_LEFT_SENSOR: XiaomiVacuumMopTimeLeftSensor,
    EntityKey.SENSOR_DIRTY_TIME_LEFT_SENSOR: XiaomiVacuumSensorDirtyTimeLeftSensor,
    EntityKey.SIDE_BRUSH_TIME_LEFT_SENSOR: XiaomiVacuumSideBrushTimeLeftSensor,
    EntityKey.TOTAL_CLEAN_AREA_SENSOR: XiaomiVacuumTotalCleanAreaSensor,
    EntityKey.TOTAL_CLEAN_COUNT_SENSOR: XiaomiVacuumTotalCleanCountSensor,
    EntityKey.TOTAL_CLEAN_TIME_SENSOR: XiaomiVacuumTotalCleanTimeSensor,
    EntityKey.CLEANING_AREA_SENSOR: XiaomiVacuumCleaningAreaSensor,
    EntityKey.CLEANING_TIME_SENSOR: XiaomiVacuumCleaningTimeSensor,
    EntityKey.LAST_CLEAN_AREA_SENSOR: XiaomiVacuumLastCleanAreaSensor,
    EntityKey.LAST_CLEAN_DURATION_SENSOR: XiaomiVacuumLastCleanDurationSensor,
    EntityKey.LAST_CLEAN_END_SENSOR: XiaomiVacuumLastCleanEndSensor,
    EntityKey.LAST_CLEAN_START_SENSOR: XiaomiVacuumLastCleanStartSensor,
    EntityKey.CURRENT_MAP_SENSOR: XiaomiVacuumCurrentMapSensor,
}

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: XiaomiVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensor entities this model advertises."""
    coordinator = entry.runtime_data.coordinator
    entities = [
        cls(coordinator=coordinator)
        for key, cls in _SENSOR_CLASSES.items()
        if key in coordinator.spec.entities
    ]
    async_add_entities(entities)

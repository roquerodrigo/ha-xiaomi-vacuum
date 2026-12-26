"""Binary sensor platform for xiaomi_vacuum."""

from typing import TYPE_CHECKING

from ..spec import EntityKey
from .battery_charging import XiaomiVacuumBatteryChargingBinarySensor
from .cleaning import XiaomiVacuumCleaningBinarySensor
from .mop_pad import XiaomiVacuumMopPadBinarySensor

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..entities import XiaomiVacuumEntity
    from ..models import XiaomiVacuumConfigEntry

__all__ = [
    "XiaomiVacuumBatteryChargingBinarySensor",
    "XiaomiVacuumCleaningBinarySensor",
    "XiaomiVacuumMopPadBinarySensor",
]

_BINARY_SENSOR_CLASSES: dict[EntityKey, type[XiaomiVacuumEntity]] = {
    EntityKey.BATTERY_CHARGING_SENSOR: XiaomiVacuumBatteryChargingBinarySensor,
    EntityKey.MOP_PAD_SENSOR: XiaomiVacuumMopPadBinarySensor,
    EntityKey.CLEANING_SENSOR: XiaomiVacuumCleaningBinarySensor,
}

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: XiaomiVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensor entities this model advertises."""
    coordinator = entry.runtime_data.coordinator
    entities = [
        cls(coordinator=coordinator)
        for key, cls in _BINARY_SENSOR_CLASSES.items()
        if key in coordinator.spec.entities
    ]
    async_add_entities(entities)

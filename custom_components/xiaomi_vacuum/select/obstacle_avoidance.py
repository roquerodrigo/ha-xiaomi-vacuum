"""Obstacle-avoidance select entity (X20 Max only)."""

from ..spec import Property
from .base import _XiaomiVacuumSelect


class XiaomiVacuumObstacleAvoidanceSelect(_XiaomiVacuumSelect):
    """Select the obstacle-avoidance strategy."""

    _attr_translation_key = "obstacle_avoidance_strategy"
    _attr_icon = "mdi:shield-car"

    _property_name = Property.OBSTACLE_AVOIDANCE_STRATEGY

    @property
    def _slug_to_value(self) -> dict[str, int]:
        return dict(self.spec.obstacle_avoidances)

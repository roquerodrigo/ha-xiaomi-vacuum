"""Mop wash area interval select entity."""

from ..spec import Property
from .base import _XiaomiVacuumSelect


class XiaomiVacuumMopWashAreaIntervalSelect(_XiaomiVacuumSelect):
    """Select how many square metres are mopped between two washes."""

    _attr_translation_key = "mop_wash_area_interval"
    _attr_icon = "mdi:texture-box"

    _property_name = Property.MOP_WASH_AREA_INTERVAL

    @property
    def _slug_to_value(self) -> dict[str, int]:
        return dict(self.spec.mop_wash_area_intervals)

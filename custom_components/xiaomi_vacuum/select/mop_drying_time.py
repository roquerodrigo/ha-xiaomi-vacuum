"""Mop drying time select entity."""

from ..spec import Property
from .base import _XiaomiVacuumSelect


class XiaomiVacuumMopDryingTimeSelect(_XiaomiVacuumSelect):
    """Select how long the dock dries the mop pads."""

    _attr_translation_key = "mop_drying_time"
    _attr_icon = "mdi:timer-sand"

    _property_name = Property.MOP_DRYING_TIME

    @property
    def _slug_to_value(self) -> dict[str, int]:
        return dict(self.spec.mop_drying_times)

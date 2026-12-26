"""Carpet cleaning method select entity."""

from ..spec import Property
from .base import _XiaomiVacuumSelect


class XiaomiVacuumCarpetCleaningMethodSelect(_XiaomiVacuumSelect):
    """Select how the robot treats carpets."""

    _attr_translation_key = "carpet_cleaning_method"
    _attr_icon = "mdi:rug"

    _property_name = Property.CARPET_CLEANING_METHOD

    @property
    def _slug_to_value(self) -> dict[str, int]:
        return dict(self.spec.carpet_cleaning_methods)

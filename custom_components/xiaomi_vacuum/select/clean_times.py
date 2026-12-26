"""Clean-times select entity."""

from ..spec import Property
from .base import _XiaomiVacuumSelect


class XiaomiVacuumCleanTimesSelect(_XiaomiVacuumSelect):
    """Select how many times the vacuum repeats a cleaning task."""

    _attr_translation_key = "clean_times"
    _attr_icon = "mdi:repeat"
    _attr_entity_category = None

    _property_name = Property.CLEAN_TIMES

    @property
    def _slug_to_value(self) -> dict[str, int]:
        return dict(self.spec.clean_times)

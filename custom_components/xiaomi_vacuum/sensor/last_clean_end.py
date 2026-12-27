"""Last-clean end sensor."""

from ..spec import Property
from .timestamp_base import _XiaomiVacuumTimestampSensor


class XiaomiVacuumLastCleanEndSensor(_XiaomiVacuumTimestampSensor):
    """When the last recorded clean ended."""

    _attr_translation_key = "last_clean_end"
    _attr_icon = "mdi:clock-end"

    _property_name = Property.LAST_CLEAN_END

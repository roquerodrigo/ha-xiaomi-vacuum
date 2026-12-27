"""Last-clean start sensor."""

from ..spec import Property
from .timestamp_base import _XiaomiVacuumTimestampSensor


class XiaomiVacuumLastCleanStartSensor(_XiaomiVacuumTimestampSensor):
    """When the last recorded clean began."""

    _attr_translation_key = "last_clean_start"
    _attr_icon = "mdi:clock-start"

    _property_name = Property.LAST_CLEAN_START

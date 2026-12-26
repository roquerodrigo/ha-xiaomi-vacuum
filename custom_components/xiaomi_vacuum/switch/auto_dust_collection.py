"""Auto dust collection switch."""

from ..spec import Property
from .base import _XiaomiVacuumSwitch


class XiaomiVacuumAutoDustCollectionSwitch(_XiaomiVacuumSwitch):
    """Empties the dust bin into the dock after each job."""

    _attr_translation_key = "auto_dust_collection"
    _attr_icon = "mdi:delete-empty"

    _property_name = Property.AUTO_DUST_COLLECTION

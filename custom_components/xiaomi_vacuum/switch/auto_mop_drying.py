"""Auto mop drying switch."""

from ..spec import Property
from .base import _XiaomiVacuumSwitch


class XiaomiVacuumAutoMopDryingSwitch(_XiaomiVacuumSwitch):
    """Dries the mop pads at the dock after each job."""

    _attr_translation_key = "auto_mop_drying"
    _attr_icon = "mdi:heat-wave"

    _property_name = Property.AUTO_MOP_DRYING

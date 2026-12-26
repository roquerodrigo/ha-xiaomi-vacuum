"""Resume-after-charge switch."""

from ..spec import Property
from .base import _XiaomiVacuumSwitch


class XiaomiVacuumResumeAfterChargeSwitch(_XiaomiVacuumSwitch):
    """Resumes an unfinished job once the robot has recharged."""

    _attr_translation_key = "resume_after_charge"
    _attr_icon = "mdi:battery-sync"

    _property_name = Property.RESUME_AFTER_CHARGE

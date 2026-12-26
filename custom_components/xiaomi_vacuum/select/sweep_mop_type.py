"""Sweep/mop type select entity."""

from homeassistant.exceptions import ServiceValidationError

from ..const import DOMAIN
from ..spec import Property
from .base import _XiaomiVacuumSelect

#: Modes that do NOT require a mop pad. All others do. Derived as a short
#: allow-list (one entry) rather than a deny-list of mop modes, so a future
#: mode added to the spec's ``sweep_mop_types`` is automatically covered.
_NO_PAD_MODES = frozenset({"sweep"})


class XiaomiVacuumSweepMopTypeSelect(_XiaomiVacuumSelect):
    """
    Select the sweep/mop type the vacuum uses while cleaning.

    The vacuum silently rejects mode changes to mop / sweep-mop / sweep-before-
    mopping when no mop pad is detected: it acks the write (code 0) but reverts
    on the next poll, surfacing in HA as the select mysteriously resetting to
    "sweep". Checking the mop-pad state before sending lets us raise a clear
    error instead.
    """

    _attr_translation_key = "sweep_mop_type"
    _attr_icon = "mdi:broom"
    _attr_entity_category = None

    _property_name = Property.SWEEP_MOP_TYPE

    @property
    def _slug_to_value(self) -> dict[str, int]:
        return dict(self.spec.sweep_mop_types)

    async def async_select_option(self, option: str) -> None:
        """Set the mode, refusing mop modes when the mop pad is not attached."""
        # An unknown pad does not block the write.
        if option not in _NO_PAD_MODES and self.coordinator.data.mop_status is False:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="mop_mode_requires_pad",
            )
        await super().async_select_option(option)

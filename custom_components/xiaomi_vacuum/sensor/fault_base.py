"""Base of the sensors that tell a fault with its text."""

from typing import TYPE_CHECKING

from homeassistant.components.sensor import SensorEntity

from ..entities import XiaomiVacuumEntity

if TYPE_CHECKING:
    from ..models import ReportedFault, VacuumState


class _XiaomiVacuumFaultSensor(XiaomiVacuumEntity, SensorEntity):
    """
    A sensor of a fault, which changes once for each: when its text was looked up.

    There is no fault to tell while the first one of all is being looked up.
    """

    @property
    def available(self) -> bool:
        """Return whether there is a fault, or none, to tell."""
        return super().available and self._fault is not None

    @property
    def _fault(self) -> ReportedFault | None:
        state: VacuumState | None = self.coordinator.data
        return state.reported_fault if state is not None else None

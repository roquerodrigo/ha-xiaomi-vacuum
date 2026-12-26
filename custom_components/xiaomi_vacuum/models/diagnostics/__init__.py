"""Models of the diagnostics dump."""

from .diagnostics_device import XiaomiVacuumDiagnosticsDevice
from .diagnostics_entry import XiaomiVacuumDiagnosticsEntry
from .diagnostics_payload import XiaomiVacuumDiagnosticsPayload

__all__ = [
    "XiaomiVacuumDiagnosticsDevice",
    "XiaomiVacuumDiagnosticsEntry",
    "XiaomiVacuumDiagnosticsPayload",
]

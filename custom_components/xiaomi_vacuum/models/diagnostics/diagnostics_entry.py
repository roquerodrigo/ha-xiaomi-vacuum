"""Entry section of the diagnostics dump."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from ..json_types import JsonObject


class XiaomiVacuumDiagnosticsEntry(TypedDict):
    """Redacted snapshot of the config entry."""

    title: str
    version: int
    domain: str
    data: JsonObject

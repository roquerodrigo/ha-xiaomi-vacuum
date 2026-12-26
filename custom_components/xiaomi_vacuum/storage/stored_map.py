"""The map on the disk."""

from typing import TYPE_CHECKING, NotRequired, TypedDict

if TYPE_CHECKING:
    from ..models import MapCalibration, MapRoom


class StoredMap(TypedDict):
    """A map in the storage; later fields arrived after ``png_b64``."""

    png_b64: str
    calibration: NotRequired[MapCalibration]
    rooms: NotRequired[list[MapRoom]]

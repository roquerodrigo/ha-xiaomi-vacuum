"""The ways a model encodes its cloud map blob."""

from __future__ import annotations

from .dreame_map_format import DreameMapFormat
from .map_format import INTERIM_FILE_URL_ENDPOINTS, MapFormat
from .roborock_map_format import RoborockMapFormat
from .xiaomi_map_format import XiaomiMapFormat

__all__ = [
    "INTERIM_FILE_URL_ENDPOINTS",
    "DreameMapFormat",
    "MapFormat",
    "RoborockMapFormat",
    "XiaomiMapFormat",
]

"""The rooms the vacuum reports, as Home Assistant maps them to areas."""

from .redaction import redact_room_names
from .room_information import parse_room_segments

__all__ = ["parse_room_segments", "redact_room_names"]

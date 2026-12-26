"""The rooms the vacuum reports, as Home Assistant maps them to areas."""

from .room_information import parse_room_segments

__all__ = ["parse_room_segments"]

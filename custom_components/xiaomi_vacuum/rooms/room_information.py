"""Rooms of the ``room-information`` property."""

import json
from typing import TYPE_CHECKING

from homeassistant.components.vacuum import Segment

from ..const import LOGGER

if TYPE_CHECKING:
    from ..models import JsonObject, JsonValue

# Column/key aliases for room id and name across both payload shapes
# (object-array on the X20 Max, table/matrix on the S20+). Keys are matched
# verbatim against object-array dicts; for the table format the header row is
# case-folded first, so lowercase spellings cover both original and folded forms.
_ID_HEADERS = ("id", "room_id", "roomId", "roomid")
_NAME_HEADERS = ("room_name", "roomName", "name", "roomname")


def parse_room_segments(raw: str | None) -> list[Segment]:
    """
    Return the named rooms of a ``room-information``, empty when there are none.

    Two payload shapes are supported:

    * object array (X20 Max) — ``{"rooms": [{"id": 10, "name": "..."}]}`` or a
      bare list of such dicts;
    * table/matrix (S20+) — ``{"version": 2, "room_attrs": [[header...],
      [row...], ...]}`` where the first row names the columns (``id``,
      ``room_name``, …) and the rest are positional values.
    """
    if not raw:
        return []
    try:
        data: JsonValue = json.loads(raw)
    except ValueError:
        LOGGER.warning("Could not JSON-parse room_information")
        return []
    segments = [
        segment
        for room in _find_rooms(data)
        if (segment := _parse_segment(room)) is not None
    ]
    if not segments:
        # The names of the rooms stay out of the log, which ends in public issues.
        LOGGER.warning("No segments parsed from room_information")
    return segments


def _find_rooms(data: JsonValue) -> list[JsonObject]:
    if isinstance(data, list):
        return [room for room in data if isinstance(room, dict)]
    if not isinstance(data, dict):
        return []
    if isinstance(matrix := data.get("room_attrs"), list):
        # S20+-style matrix payload: first row is the header, rest are rows.
        return _rows_to_rooms(matrix)
    for key in ("rooms", "list", "data"):
        value = data.get(key)
        if isinstance(value, list):
            return [room for room in value if isinstance(room, dict)]
    return []


def _rows_to_rooms(matrix: list[JsonValue]) -> list[JsonObject]:
    """Turn an S20+ ``room_attrs`` matrix into per-room dicts keyed by header."""
    rows = [row for row in matrix if isinstance(row, list)]
    if not rows:
        return []
    header = [str(cell).casefold() if cell is not None else "" for cell in rows[0]]
    return [dict(zip(header, row, strict=False)) for row in rows[1:]]


def _parse_segment(room: JsonObject) -> Segment | None:
    """
    Pull a stable id and name out of one room, skipping the unnamed ones.

    A segment needs a label, and rooms that nobody named in Mi Home, common on
    the S20+, only clutter the mapping dialog.
    """
    room_id = next((room[k] for k in _ID_HEADERS if room.get(k) is not None), None)
    name = next((room[k] for k in _NAME_HEADERS if room.get(k) is not None), None)
    if room_id is None or name is None or not str(name).strip():
        return None
    return Segment(id=str(room_id), name=str(name).strip())

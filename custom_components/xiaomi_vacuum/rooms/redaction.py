"""The rooms of a house, without their names."""

import json
from typing import TYPE_CHECKING

from homeassistant.components.diagnostics import REDACTED

if TYPE_CHECKING:
    from ..models import JsonValue


def redact_room_names(raw: str | None) -> str | None:
    """
    Return a ``room-information`` with every text of it replaced.

    What is left tells which of the payload shapes a model has, with the ids of its
    rooms, and the names of the columns when it is a table.
    """
    if not raw:
        return raw
    try:
        document: JsonValue = json.loads(raw)
    except ValueError:
        return REDACTED
    redacted = _redact(document)
    if isinstance(document, dict) and isinstance(redacted, dict):
        match document.get("room_attrs"), redacted.get("room_attrs"):
            case [header, *_], [_, *rows]:
                redacted["room_attrs"] = [header, *rows]
    return json.dumps(redacted)


def _redact(value: JsonValue) -> JsonValue:
    match value:
        case dict():
            return {key: _redact(item) for key, item in value.items()}
        case list():
            return [_redact(item) for item in value]
        case str() if value:
            return REDACTED
    return value

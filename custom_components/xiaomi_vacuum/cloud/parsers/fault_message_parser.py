"""Parser of the message feed of the account."""

from typing import TYPE_CHECKING

from ...models import FaultEvent

if TYPE_CHECKING:
    from ...models import JsonValue


def parse_fault_message(
    message: JsonValue, *, event_id: str | None
) -> FaultEvent | None:
    """Return the fault of a message filed under ``event_id``, if one is given."""
    if not isinstance(message, dict):
        return None
    params = message.get("params")
    body = params.get("body") if isinstance(params, dict) else None
    if not isinstance(body, dict):
        return None
    if event_id is not None and body.get("event") != event_id:
        return None
    code = _parse_code(body.get("value") or body.get("extra"))
    if code is None:
        return None
    event = FaultEvent(code=code)
    title = message.get("title")
    if isinstance(title, str) and title:
        event["text"] = title
    timestamp = message.get("ctime") or message.get("time")
    if isinstance(timestamp, int) and not isinstance(timestamp, bool) and timestamp > 0:
        event["timestamp"] = timestamp
    return event


def _parse_code(value: JsonValue) -> int | None:
    if not isinstance(value, list) or not value:
        return None
    raw_code = value[0]
    if not isinstance(raw_code, (str, int, float)) or isinstance(raw_code, bool):
        return None
    try:
        code = int(raw_code)
    except ValueError, OverflowError:
        return None
    if code <= 0 or (isinstance(raw_code, float) and raw_code != code):
        return None
    return code

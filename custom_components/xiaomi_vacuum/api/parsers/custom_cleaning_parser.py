"""Parser of the custom cleanings saved in the Mi Home app."""

import json
from typing import TYPE_CHECKING

from ...const import LOGGER
from ...models import CustomCleaning

if TYPE_CHECKING:
    from xiaomi_vacuum_sdk import PropertyValue

    from ...models import JsonValue


def parse_custom_cleanings(raw: PropertyValue) -> list[CustomCleaning]:
    """Return the cleanings of ``user-define-sweep-cfg``, skipping malformed ones."""
    if not isinstance(raw, str) or not raw:
        return []
    try:
        config: JsonValue = json.loads(raw)
    except ValueError:
        LOGGER.debug("The custom cleanings are not JSON (%s characters)", len(raw))
        return []
    labels = config.get("user_labels") if isinstance(config, dict) else None
    if not isinstance(labels, list):
        return []
    cleanings: list[CustomCleaning] = []
    for label in labels:
        if not isinstance(label, dict):
            continue
        identifier = label.get("id")
        name = label.get("name")
        if isinstance(identifier, int) and isinstance(name, str):
            cleanings.append(CustomCleaning(identifier=identifier, name=name))
    return cleanings

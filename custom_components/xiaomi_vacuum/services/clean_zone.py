"""The ``clean_zone`` action."""

from typing import TYPE_CHECKING

import probatio
from homeassistant.components.vacuum import DOMAIN as VACUUM_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_platform_entity_service

from ..const import DOMAIN
from ..models import CleaningZone

if TYPE_CHECKING:
    from collections.abc import Sequence

_ZONE_CORNERS = probatio.ExactSequence([probatio.Coerce(int)] * 4)
_ZONE = probatio.All(list, _ZONE_CORNERS, list)
_REPEATS = probatio.All(probatio.Coerce(int), probatio.Range(min=1))


@callback
def async_register_clean_zone(hass: HomeAssistant) -> None:
    """Register the action, which calls ``async_clean_zone`` of the entity."""
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        "clean_zone",
        entity_domain=VACUUM_DOMAIN,
        func="async_clean_zone",
        schema={
            probatio.Required("zones"): probatio.All(
                cv.ensure_list, probatio.Length(min=1), [_ZONE]
            ),
            probatio.Optional("repeats"): _REPEATS,
        },
    )


def parse_cleaning_zone(corners: Sequence[int]) -> CleaningZone:
    """Build a zone from two opposite corners given as ``[x1, y1, x2, y2]``."""
    x1, y1, x2, y2 = corners
    return CleaningZone(
        left=min(x1, x2),
        bottom=min(y1, y2),
        right=max(x1, x2),
        top=max(y1, y2),
    )

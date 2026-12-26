"""Form that changes the region or the account of an entry."""

import probatio
from homeassistant.helpers.selector import BooleanSelector

from .region_schema import build_region_schema

CONF_SIGN_IN = "sign_in"


def build_reconfigure_schema(default: str) -> probatio.Schema:
    """Return the form with the region of the entry already picked."""
    return build_region_schema(default).extend(
        {probatio.Optional(CONF_SIGN_IN, default=False): BooleanSelector()}
    )

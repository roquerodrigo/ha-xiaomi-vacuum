"""Form that asks for the region of the Xiaomi account."""

import probatio
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from ..const import CLOUD_REGIONS, CONF_CLOUD_COUNTRY


def build_region_schema(default: str) -> probatio.Schema:
    """Return the form with a region already picked."""
    return probatio.Schema(
        {
            probatio.Required(CONF_CLOUD_COUNTRY, default=default): SelectSelector(
                SelectSelectorConfig(
                    options=list(CLOUD_REGIONS),
                    translation_key="cloud_country",
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
    )

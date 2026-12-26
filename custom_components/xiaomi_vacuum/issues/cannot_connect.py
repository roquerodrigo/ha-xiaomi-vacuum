"""Issue of a vacuum that does not answer."""

from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers import issue_registry as ir

from ..const import CONF_HOST, DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import XiaomiVacuumConfigEntry


@callback
def async_create_cannot_connect_issue(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> None:
    """Tell the user that the vacuum of an entry does not answer."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        _issue_id(entry),
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="cannot_connect",
        translation_placeholders={
            "name": entry.title,
            "host": entry.data[CONF_HOST],
        },
    )


@callback
def async_delete_cannot_connect_issue(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> None:
    """Withdraw the issue of an entry, if there is one."""
    ir.async_delete_issue(hass, DOMAIN, _issue_id(entry))


def _issue_id(entry: XiaomiVacuumConfigEntry) -> str:
    return f"cannot_connect_{entry.entry_id}"

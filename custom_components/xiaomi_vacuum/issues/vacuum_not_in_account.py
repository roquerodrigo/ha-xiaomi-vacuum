"""Issue of a vacuum that the Xiaomi account does not list."""

from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers import issue_registry as ir

from ..const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import XiaomiVacuumConfigEntry


@callback
def async_create_vacuum_not_in_account_issue(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> None:
    """Tell the user why there is no map: signing in again would not bring it."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        _issue_id(entry),
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="vacuum_not_in_account",
        translation_placeholders={"name": entry.title},
    )


@callback
def async_delete_vacuum_not_in_account_issue(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> None:
    """Withdraw the issue of an entry, if there is one."""
    ir.async_delete_issue(hass, DOMAIN, _issue_id(entry))


def _issue_id(entry: XiaomiVacuumConfigEntry) -> str:
    return f"vacuum_not_in_account_{entry.entry_id}"

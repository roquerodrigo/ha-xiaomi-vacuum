"""Issue of a vacuum whose model has no spec."""

from typing import TYPE_CHECKING
from urllib.parse import urlencode

from homeassistant.core import callback
from homeassistant.helpers import issue_registry as ir

from ..const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import XiaomiVacuumConfigEntry

_REQUEST_URL = "https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/new"


@callback
def async_create_unsupported_model_issue(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry, model: str
) -> None:
    """
    Tell the user that the model of an entry is unknown and how to ask for it.

    The vacuum works with the default spec meanwhile, but some entities may be
    wrong, such as the status codes and what the dock can do.
    """
    ir.async_create_issue(
        hass,
        DOMAIN,
        _issue_id(entry),
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="unsupported_model",
        translation_placeholders={
            "name": entry.title,
            "model": model,
            "request_url": _support_request_url(model),
        },
    )


@callback
def async_delete_unsupported_model_issue(
    hass: HomeAssistant, entry: XiaomiVacuumConfigEntry
) -> None:
    """Withdraw the issue of an entry, if there is one."""
    ir.async_delete_issue(hass, DOMAIN, _issue_id(entry))


def _issue_id(entry: XiaomiVacuumConfigEntry) -> str:
    return f"unsupported_model_{entry.entry_id}"


def _support_request_url(model: str) -> str:
    """Return the model support form of GitHub, prefilled with the model."""
    query = urlencode(
        {
            "template": "model_support.yml",
            "title": f"Add support for {model}",
            "model": model,
        }
    )
    return f"{_REQUEST_URL}?{query}"

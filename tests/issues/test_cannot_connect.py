from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.issues import (
    async_create_cannot_connect_issue,
    async_delete_cannot_connect_issue,
)

ENTRY = MockConfigEntry(
    domain=DOMAIN, entry_id="e1", title="Vacuum", data={"host": "192.0.2.1"}
)


async def test_it_names_the_vacuum_and_goes_away(hass):
    async_create_cannot_connect_issue(hass, ENTRY)
    async_create_cannot_connect_issue(hass, ENTRY)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "cannot_connect_e1")
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.is_fixable is False
    assert issue.translation_key == "cannot_connect"
    assert issue.translation_placeholders == {"name": "Vacuum", "host": "192.0.2.1"}

    async_delete_cannot_connect_issue(hass, ENTRY)
    async_delete_cannot_connect_issue(hass, ENTRY)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "cannot_connect_e1") is None

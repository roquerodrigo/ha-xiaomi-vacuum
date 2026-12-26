from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.issues import (
    async_create_unsupported_model_issue,
    async_delete_unsupported_model_issue,
)

ENTRY = MockConfigEntry(domain=DOMAIN, entry_id="e1", title="Vacuum")


async def test_it_links_to_the_prefilled_request_and_goes_away(hass):
    async_create_unsupported_model_issue(hass, ENTRY, "xiaomi.vacuum.zzzzz")
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "unsupported_model_e1")
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.is_fixable is False
    assert issue.translation_key == "unsupported_model"
    assert issue.translation_placeholders == {
        "name": "Vacuum",
        "model": "xiaomi.vacuum.zzzzz",
        "request_url": (
            "https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/new"
            "?template=model_support.yml"
            "&title=Add+support+for+xiaomi.vacuum.zzzzz"
            "&model=xiaomi.vacuum.zzzzz"
        ),
    }

    async_delete_unsupported_model_issue(hass, ENTRY)
    async_delete_unsupported_model_issue(hass, ENTRY)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "unsupported_model_e1") is None

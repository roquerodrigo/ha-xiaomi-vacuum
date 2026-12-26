import pytest
from homeassistant.helpers import device_registry as dr

from custom_components.xiaomi_vacuum.const import DOMAIN
from tests.installation import ENTRY_ID, installed_entry
from tests.vacuum_device import FakeVacuum, connected


@pytest.fixture
async def device(hass, request):
    vacuum = FakeVacuum("xiaomi.vacuum.b108gl")
    vacuum.mac = getattr(request, "param", vacuum.mac)
    entry = installed_entry(vacuum, without=("name", "cloud_ssecurity"))
    entry.add_to_hass(hass)
    with connected(vacuum):
        assert await hass.config_entries.async_setup(entry.entry_id)
        yield dr.async_get(hass).async_get_device_by_identifier(
            (DOMAIN, ENTRY_ID), ENTRY_ID
        )
        await hass.config_entries.async_unload(entry.entry_id)


async def test_a_vacuum_without_a_name_has_its_model(device):
    assert device.name == "xiaomi.vacuum.b108gl"


@pytest.mark.parametrize("device", [None], indirect=True)
async def test_a_vacuum_that_tells_no_mac_has_no_connection(device):
    assert device.connections == set()

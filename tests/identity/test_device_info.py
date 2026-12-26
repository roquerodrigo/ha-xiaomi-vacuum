from pytest_homeassistant.common import MockConfigEntry

from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.identity import (
    async_store_device_info,
    stored_device_info,
)
from custom_components.xiaomi_vacuum.models import XiaomiVacuumDeviceInfo
from custom_components.xiaomi_vacuum.spec import DEFAULT_MODEL

INFO = XiaomiVacuumDeviceInfo(
    model="xiaomi.vacuum.b108gl",
    mac_address="AA:BB:CC:DD:EE:FF",
    firmware_version="1.0.0",
    hardware_version="rev1",
)


async def test_it_comes_back_as_it_was_stored(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "192.0.2.1"})
    entry.add_to_hass(hass)
    async_store_device_info(hass, entry, INFO)
    assert entry.data == {
        "host": "192.0.2.1",
        "device_info": {
            "model": "xiaomi.vacuum.b108gl",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "firmware_version": "1.0.0",
            "hardware_version": "rev1",
        },
    }
    assert stored_device_info(entry.data) == INFO


def test_there_is_none_before_the_first_setup():
    assert stored_device_info({}) is None
    assert stored_device_info({"device_info": {}}) is None


def test_a_field_that_was_not_stored_is_unknown():
    assert stored_device_info({"device_info": {"mac_address": None}}) == (
        XiaomiVacuumDeviceInfo(DEFAULT_MODEL, None, None, None)
    )

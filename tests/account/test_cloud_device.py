import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.xiaomi_vacuum.account.cloud_device import (
    async_store_cloud_device,
    stored_cloud_device,
)
from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.models import XiaomiCloudDevice

TOKEN = "0" * 32

DEVICE = XiaomiCloudDevice(
    device_id="1154085352",
    name="X20 Max",
    model="xiaomi.vacuum.d109gl",
    token=TOKEN,
    country="de",
    local_ip="192.168.1.50",
    mac="AA:BB:CC:DD:EE:FF",
)
STORED = {
    "device_id": "1154085352",
    "name": "X20 Max",
    "model": "xiaomi.vacuum.d109gl",
    "country": "de",
    "local_ip": "192.168.1.50",
    "mac": "AA:BB:CC:DD:EE:FF",
}


def _config(stored, country="de"):
    return {"token": TOKEN, "cloud_country": country, "cloud_device": stored}


async def test_it_is_stored_without_its_token(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"token": TOKEN})
    entry.add_to_hass(hass)
    async_store_cloud_device(hass, entry, DEVICE)
    assert entry.data == {"token": TOKEN, "cloud_device": STORED}


def test_the_stored_device_takes_the_token_of_the_entry():
    assert stored_cloud_device(_config(STORED)) == DEVICE


def test_optional_fields_may_be_absent():
    stored = {
        "device_id": "1",
        "name": "",
        "model": "xiaomi.vacuum.b108gl",
        "country": "us",
    }
    assert stored_cloud_device(_config(stored, "us")) == XiaomiCloudDevice(
        "1", "", "xiaomi.vacuum.b108gl", TOKEN, "us"
    )


@pytest.mark.parametrize("stored", [None, "garbage", ["list"]])
def test_non_object_is_discarded(stored):
    assert stored_cloud_device(_config(stored)) is None


@pytest.mark.parametrize("missing", ["device_id", "name", "model", "country"])
def test_missing_required_field_is_discarded(missing):
    stored = {key: value for key, value in STORED.items() if key != missing}
    assert stored_cloud_device(_config(stored)) is None


def test_a_device_of_another_region_is_discarded():
    assert stored_cloud_device(_config(STORED, "us")) is None


def test_the_token_is_not_printed():
    assert TOKEN not in repr(DEVICE)

import base64

import pytest

from custom_components.xiaomi_vacuum.models import VacuumMap
from custom_components.xiaomi_vacuum.storage import XiaomiVacuumMapStore

KEY = "xiaomi_vacuum.map_test-entry"
CALIBRATION = {
    "origin_x": -2750.0,
    "origin_y": -7800.0,
    "resolution": 50.0,
    "width": 115,
    "height": 241,
    "scale": 8.0,
    "border": 12,
}
PNG = base64.b64encode(b"CACHEDPNG").decode()


def _write(hass_storage, data):
    hass_storage[KEY] = {"version": 1, "key": KEY, "data": data}


@pytest.fixture
def store(hass):
    return XiaomiVacuumMapStore(hass, "test-entry")


async def test_there_is_none_at_first(store):
    assert await store.async_load() is None


async def test_a_map_comes_back(store, hass_storage):
    rooms = [{"id": "1", "name": "Kitchen"}]
    _write(hass_storage, {"png_b64": PNG, "calibration": CALIBRATION, "rooms": rooms})
    assert await store.async_load() == VacuumMap(
        png=b"CACHEDPNG", calibration=CALIBRATION, rooms=tuple(rooms)
    )


async def test_a_map_older_than_the_calibration_comes_back(store, hass_storage):
    _write(hass_storage, {"png_b64": PNG})
    assert await store.async_load() == VacuumMap(png=b"CACHEDPNG")


@pytest.mark.parametrize("data", [{"png_b64": "!!!not base64!!!"}, {"other": 1}])
async def test_a_damaged_file_is_not_a_map(store, hass_storage, data):
    _write(hass_storage, data)
    assert await store.async_load() is None

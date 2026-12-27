import base64

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.xiaomi_vacuum.models import MapLocation, VacuumMap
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


@pytest.fixture
def wait(hass, freezer):
    async def wait(seconds: float) -> None:
        freezer.tick(seconds)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    return wait


async def test_only_the_last_map_of_a_cleaning_is_written(store, hass_storage, wait):
    for number in range(30):
        store.async_schedule_save(VacuumMap(png=f"map {number}".encode()))
        await wait(20)
    assert KEY not in hass_storage
    await wait(300)
    written = hass_storage[KEY]["data"]
    assert base64.b64decode(written["png_b64"]) == b"map 29"
    assert set(written) == {"png_b64"}


async def test_what_is_written_can_be_read_by_the_previous_releases(
    store, hass_storage
):
    rooms = ({"id": "1", "name": "Kitchen"},)
    store.async_schedule_save(
        VacuumMap(png=b"CACHEDPNG", calibration=CALIBRATION, rooms=rooms)
    )
    await store.async_flush()
    assert hass_storage[KEY]["version"] == 1
    assert hass_storage[KEY]["data"] == {
        "png_b64": PNG,
        "calibration": CALIBRATION,
        "rooms": list(rooms),
    }


async def test_the_location_is_not_written(store, hass_storage):
    """A position restored after a restart would be stale."""
    location = MapLocation(None, None, None, cleaned_path={}, path=[])
    store.async_schedule_save(VacuumMap(png=b"CACHEDPNG", location=location))
    await store.async_flush()
    assert hass_storage[KEY]["data"] == {"png_b64": PNG}


async def test_a_map_that_waits_is_written_when_home_assistant_stops(
    hass, store, hass_storage
):
    store.async_schedule_save(VacuumMap(png=b"CACHEDPNG"))
    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"] == {"png_b64": PNG}


async def test_nothing_is_written_twice(store, hass_storage, wait):
    store.async_schedule_save(VacuumMap(png=b"CACHEDPNG"))
    await store.async_flush()
    del hass_storage[KEY]
    await store.async_flush()
    await wait(301)
    assert KEY not in hass_storage

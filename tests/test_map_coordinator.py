from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed
from xiaomi_vacuum_sdk import CoordinateSystem, RenderOptions

from custom_components.xiaomi_vacuum.map_coordinator import (
    MAP_CLEANING_UPDATE_INTERVAL,
    MAP_UPDATE_INTERVAL,
    XiaomiVacuumMapCoordinator,
)
from custom_components.xiaomi_vacuum.spec import C102GL, D109GL, MODELS


def _state_coord(map_obj_name="0/abc"):
    sc = MagicMock()
    sc.data = {"map_obj_name": map_obj_name} if map_obj_name else {}
    sc.config_entry.entry_id = "test-entry"
    sc.spec = D109GL
    return sc


def _cloud(map_bytes=b"BIN"):
    cloud = MagicMock()
    cloud.async_get_map_bytes = AsyncMock(return_value=map_bytes)
    return cloud


MAP_DATA = SimpleNamespace(width=115, height=241, segments=())

# The real projection the SDK renderer would have drawn with, so the
# calibration the coordinator derives is checked against the genuine type.
COORDINATES = CoordinateSystem(
    origin_x=-2750.0,
    origin_y=-7800.0,
    resolution=50.0,
    grid_height=241,
    scale=RenderOptions().scale,
    offset=RenderOptions().border,
)

CALIBRATION = {
    "origin_x": -2750.0,
    "origin_y": -7800.0,
    "resolution": 50.0,
    "width": 115,
    "height": 241,
    "scale": 8.0,
    "border": 12,
}


def _rendered(png=b"FAKEPNG", calibration=CALIBRATION):
    # Xiaomi maps carry no rooms; theirs come from a property.
    return {"png": png, "calibration": calibration, "rooms": []}


def _fake_renderer(coord, png=b"FAKEPNG", error=None):
    """Replace the SDK renderer with one returning a canned RenderedMap."""
    coord._renderer = MagicMock()
    coord._renderer.render_map = MagicMock(
        return_value=SimpleNamespace(
            png=png, map_data=MAP_DATA, coordinates=COORDINATES
        ),
        side_effect=error,
    )


def test_update_interval_is_60s():
    from datetime import timedelta

    assert timedelta(seconds=60) == MAP_UPDATE_INTERVAL


async def test_update_returns_data_when_state_data_is_none(hass):
    # Regression: robot offline since startup → state coordinator never
    # succeeded → data is None; must keep serving the cache, not crash.
    sc = _state_coord()
    sc.data = None
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), sc)
    coord.data = _rendered(b"RESTORED")
    assert await coord._async_update_data() == _rendered(b"RESTORED")


async def test_update_persists_png_and_calibration_to_store(hass, hass_storage):
    cloud = _cloud()
    coord = XiaomiVacuumMapCoordinator(hass, cloud, _state_coord())
    _fake_renderer(coord)
    assert await coord._async_update_data() == _rendered()

    import base64

    stored = hass_storage["xiaomi_vacuum.map_test-entry"]["data"]
    assert base64.b64decode(stored["png_b64"]) == b"FAKEPNG"
    assert stored["calibration"] == CALIBRATION


async def test_async_load_cached_restores_png_and_calibration(hass, hass_storage):
    import base64

    hass_storage["xiaomi_vacuum.map_test-entry"] = {
        "version": 1,
        "key": "xiaomi_vacuum.map_test-entry",
        "data": {
            "png_b64": base64.b64encode(b"CACHEDPNG").decode(),
            "calibration": CALIBRATION,
        },
    }
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), _state_coord())
    await coord.async_load_cached()
    assert coord.data == _rendered(b"CACHEDPNG")


async def test_async_load_cached_tolerates_legacy_png_only_cache(hass, hass_storage):
    """A cache written before calibration existed still restores the PNG."""
    import base64

    hass_storage["xiaomi_vacuum.map_test-entry"] = {
        "version": 1,
        "key": "xiaomi_vacuum.map_test-entry",
        "data": {"png_b64": base64.b64encode(b"CACHEDPNG").decode()},
    }
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), _state_coord())
    await coord.async_load_cached()
    assert coord.data == _rendered(b"CACHEDPNG", calibration=None)


async def test_async_load_cached_noop_when_store_empty(hass):
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), _state_coord())
    await coord.async_load_cached()
    assert coord.data is None


async def test_async_load_cached_ignores_corrupt_payload(hass, hass_storage):
    hass_storage["xiaomi_vacuum.map_test-entry"] = {
        "version": 1,
        "key": "xiaomi_vacuum.map_test-entry",
        "data": {"png_b64": "!!!not base64!!!"},
    }
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), _state_coord())
    await coord.async_load_cached()
    assert coord.data is None


async def test_update_returns_data_when_no_map_obj_name(hass):
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), _state_coord(map_obj_name=None))
    coord.data = _rendered(b"PREVIOUS")
    result = await coord._async_update_data()
    assert result == _rendered(b"PREVIOUS")


async def test_update_returns_data_when_cloud_returns_no_bytes(hass):
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(map_bytes=None), _state_coord())
    coord.data = _rendered(b"OLD")
    result = await coord._async_update_data()
    assert result == _rendered(b"OLD")


async def test_update_skips_parse_when_blob_unchanged(hass):
    cloud = _cloud(map_bytes=b"BIN")
    coord = XiaomiVacuumMapCoordinator(hass, cloud, _state_coord())
    coord.data = _rendered(b"RENDERED")
    coord._last_raw = b"BIN"
    _fake_renderer(coord)
    result = await coord._async_update_data()
    assert result == _rendered(b"RENDERED")
    coord._renderer.render_map.assert_not_called()


async def test_update_returns_data_when_payload_has_no_image(hass):
    from xiaomi_vacuum_sdk import MapParseError

    cloud = _cloud()
    coord = XiaomiVacuumMapCoordinator(hass, cloud, _state_coord())
    coord.data = _rendered(b"OLD")
    _fake_renderer(coord, error=MapParseError("no map image"))
    result = await coord._async_update_data()
    assert result == _rendered(b"OLD")


async def test_update_returns_rendered_map_on_success(hass):
    cloud = _cloud()
    coord = XiaomiVacuumMapCoordinator(hass, cloud, _state_coord())
    _fake_renderer(coord)
    result = await coord._async_update_data()
    assert result == _rendered()


async def test_update_retries_parse_after_failure_with_same_blob(hass):
    """A failed parse must not mark the blob as seen — the next poll retries."""
    cloud = _cloud(map_bytes=b"BIN")
    coord = XiaomiVacuumMapCoordinator(hass, cloud, _state_coord())
    _fake_renderer(coord, error=RuntimeError("bad blob"))
    with pytest.raises(UpdateFailed):
        await coord._async_update_data()
    with pytest.raises(UpdateFailed):
        await coord._async_update_data()
    assert coord._renderer.render_map.call_count == 2
    assert coord._last_raw is None


async def test_update_raises_update_failed_on_exception(hass):
    cloud = _cloud()
    cloud.async_get_map_bytes = AsyncMock(side_effect=RuntimeError("boom"))
    coord = XiaomiVacuumMapCoordinator(hass, cloud, _state_coord())
    with pytest.raises(UpdateFailed):
        await coord._async_update_data()


async def test_update_starts_reauth_and_keeps_map_when_session_expired(hass):
    from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError

    cloud = _cloud()
    cloud.async_get_map_bytes = AsyncMock(
        side_effect=XiaomiCloudAuthError("HTTP 426: SERVICETOKEN_EXPIRED")
    )
    state_coord = _state_coord()
    coord = XiaomiVacuumMapCoordinator(hass, cloud, state_coord)
    coord.data = _rendered(b"CACHED")
    result = await coord._async_update_data()
    assert result == _rendered(b"CACHED")
    state_coord.config_entry.async_start_reauth.assert_called_once_with(hass)


def test_extract_obj_name_from_json_envelope():
    raw = '{"index":123,"obj_name":"a/b/c"}'
    assert XiaomiVacuumMapCoordinator._extract_obj_name(raw) == "a/b/c"


def test_extract_obj_name_falls_back_to_raw_when_not_json():
    s = "plain/string"
    assert XiaomiVacuumMapCoordinator._extract_obj_name(s) == s


def test_extract_obj_name_returns_none_for_empty():
    assert XiaomiVacuumMapCoordinator._extract_obj_name(None) is None
    assert XiaomiVacuumMapCoordinator._extract_obj_name("") is None


async def test_update_skips_when_no_device_resolved(hass):
    cloud = _cloud()
    cloud.device = None
    coord = XiaomiVacuumMapCoordinator(hass, cloud, _state_coord())
    coord.data = _rendered(b"OLD")
    assert await coord._async_update_data() == _rendered(b"OLD")


def test_render_blob_parses_the_blob_once(hass):
    """One `render_map` call serves both the image and the calibration."""
    cloud = _cloud()
    coord = XiaomiVacuumMapCoordinator(hass, cloud, _state_coord())
    _fake_renderer(coord, png=b"P")
    rendered = coord._render_blob(b"raw", "xiaomi.vacuum.d109gl", "1234")
    # The SDK owns the `xiaomi.` -> `mi.` key normalization; the coordinator
    # hands over the full model string and the blob untouched.
    coord._renderer.render_map.assert_called_once_with(
        b"raw", model="xiaomi.vacuum.d109gl", device_id="1234"
    )
    assert rendered == _rendered(b"P")


def test_render_blob_calibration_describes_the_rendered_geometry(hass):
    """The calibration mirrors the projection `render_map` reports, not guesses."""
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), _state_coord())
    _fake_renderer(coord)
    calibration = coord._render_blob(b"raw", "xiaomi.vacuum.d109gl", "1")["calibration"]
    assert calibration["origin_x"] == COORDINATES.origin_x
    assert calibration["origin_y"] == COORDINATES.origin_y
    assert calibration["resolution"] == COORDINATES.resolution
    assert calibration["height"] == COORDINATES.grid_height
    assert calibration["width"] == MAP_DATA.width
    assert calibration["scale"] == COORDINATES.scale
    # RenderOptions.border is an int; CoordinateSystem widens it to float.
    assert calibration["border"] == RenderOptions().border
    assert isinstance(calibration["border"], int)


def test_render_blob_keeps_only_the_calibration_not_the_parsed_map(hass):
    """The coordinator payload stays small and JSON-serializable for the store."""
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), _state_coord())
    _fake_renderer(coord)
    rendered = coord._render_blob(b"raw", "xiaomi.vacuum.d109gl", "1")
    assert set(rendered) == {"png", "calibration", "rooms"}
    assert set(rendered["calibration"]) == set(CALIBRATION)


def test_render_blob_returns_none_when_payload_not_drawable(hass):
    from xiaomi_vacuum_sdk import MapParseError

    cloud = _cloud()
    coord = XiaomiVacuumMapCoordinator(hass, cloud, _state_coord())
    _fake_renderer(coord, error=MapParseError("no map image"))
    assert coord._render_blob(b"raw", "xiaomi.vacuum.d109gl", "1") is None


def test_render_blob_propagates_decrypt_errors(hass):
    """A blob that does not decrypt is a real failure, retried by the next poll."""
    from xiaomi_vacuum_sdk import MapDecryptError

    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), _state_coord())
    _fake_renderer(coord, error=MapDecryptError("bad key"))
    with pytest.raises(MapDecryptError):
        coord._render_blob(b"raw", "xiaomi.vacuum.d109gl", "1")


# X20 Max status codes: 4 Sweeping (job underway), 9 Charged (job finished),
# 7 GoWash (reported both mid-job and after it).
SWEEPING, CHARGED, GO_WASH = 4, 9, 7


def _following_coordinator(hass):
    sc = _state_coord()
    coord = XiaomiVacuumMapCoordinator(hass, _cloud(), sc)
    # The refresh is handed to the (mocked) entry as a background task.
    coord.async_request_refresh = MagicMock()
    coord.config_entry = MagicMock()
    return coord, sc


def test_cleaning_update_interval_is_20s():
    from datetime import timedelta

    assert timedelta(seconds=20) == MAP_CLEANING_UPDATE_INTERVAL


async def test_job_start_polls_faster_and_fetches_the_map(hass):
    coord, sc = _following_coordinator(hass)
    sc.data = {"status": SWEEPING}
    coord.async_follow_cleaning_job()
    assert coord.update_interval == MAP_CLEANING_UPDATE_INTERVAL
    coord.config_entry.async_create_background_task.assert_called_once()


async def test_job_end_restores_the_idle_cadence(hass):
    coord, sc = _following_coordinator(hass)
    sc.data = {"status": SWEEPING}
    coord.async_follow_cleaning_job()
    sc.data = {"status": CHARGED}
    coord.async_follow_cleaning_job()
    assert coord.update_interval == MAP_UPDATE_INTERVAL
    assert coord.config_entry.async_create_background_task.call_count == 2


async def test_unchanged_job_state_schedules_nothing(hass):
    coord, sc = _following_coordinator(hass)
    sc.data = {"status": CHARGED}
    coord.async_follow_cleaning_job()
    assert coord.update_interval == MAP_UPDATE_INTERVAL
    coord.config_entry.async_create_background_task.assert_not_called()


@pytest.mark.parametrize("data", [None, {"status": GO_WASH}, {"status": None}])
async def test_inconclusive_state_keeps_the_current_cadence(hass, data):
    coord, sc = _following_coordinator(hass)
    sc.data = {"status": SWEEPING}
    coord.async_follow_cleaning_job()
    sc.data = data
    coord.async_follow_cleaning_job()
    assert coord.update_interval == MAP_CLEANING_UPDATE_INTERVAL
    coord.config_entry.async_create_background_task.assert_called_once()


def _status_with_signal(spec, signal):
    return next(
        code for code, job in spec.cleaning_job_signals.items() if job is signal
    )


@pytest.mark.parametrize("model", sorted(MODELS))
async def test_every_model_follows_its_cleaning_job(hass, model):
    from custom_components.xiaomi_vacuum.spec import CleaningJobSignal

    coord, sc = _following_coordinator(hass)
    sc.spec = MODELS[model]
    sc.data = {"status": _status_with_signal(sc.spec, CleaningJobSignal.IN_PROGRESS)}
    coord.async_follow_cleaning_job()
    assert coord.update_interval == MAP_CLEANING_UPDATE_INTERVAL
    sc.data = {"status": _status_with_signal(sc.spec, CleaningJobSignal.FINISHED)}
    coord.async_follow_cleaning_job()
    assert coord.update_interval == MAP_UPDATE_INTERVAL


async def test_task_status_decides_the_cadence_on_models_that_publish_it(hass):
    coord, sc = _following_coordinator(hass)
    sc.spec = C102GL
    # X20+ status 6 (charging) is reported both mid-job and after it.
    sc.data = {"status": 6, "task_status": 1}
    coord.async_follow_cleaning_job()
    assert coord.update_interval == MAP_CLEANING_UPDATE_INTERVAL
    sc.data = {"status": 6, "task_status": 0}
    coord.async_follow_cleaning_job()
    assert coord.update_interval == MAP_UPDATE_INTERVAL


def test_a_retry_reply_is_not_an_object_name():
    assert XiaomiVacuumMapCoordinator._extract_obj_name("retry") is None

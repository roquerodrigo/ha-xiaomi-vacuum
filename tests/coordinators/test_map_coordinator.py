from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.helpers.update_coordinator import (
    UpdateFailed,
    UpdateFailedUnreachable,
)
from xiaomi_vacuum_sdk import (
    CoordinateSystem,
    MapDecryptError,
    MapParseError,
    MapPoint,
    RenderOptions,
)

from custom_components.xiaomi_vacuum.cloud import (
    XiaomiCloudAuthError,
    XiaomiCloudConnectionError,
)
from custom_components.xiaomi_vacuum.coordinators import XiaomiVacuumMapCoordinator
from custom_components.xiaomi_vacuum.models import (
    MapLocation,
    VacuumMap,
    VacuumState,
    XiaomiCloudDevice,
)
from custom_components.xiaomi_vacuum.spec import (
    C102GL,
    D109GL,
    MODELS,
    CleaningJobSignal,
)

# X20 Max status codes: 4 Sweeping (job underway), 9 Charged (job finished),
# 7 GoWash (reported both mid-job and after it).
SWEEPING, CHARGED, GO_WASH = 4, 9, 7

IDLE_INTERVAL = timedelta(seconds=60)
CLEANING_INTERVAL = timedelta(seconds=20)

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
SEGMENTS = (SimpleNamespace(id=3, name="Kitchen"), SimpleNamespace(id=4, name=""))
DRAWN = VacuumMap(
    png=b"FAKEPNG",
    calibration={
        "origin_x": -2750.0,
        "origin_y": -7800.0,
        "resolution": 50.0,
        "width": 115,
        "height": 241,
        "scale": 8.0,
        "border": 12,
    },
    rooms=({"id": "3", "name": "Kitchen"}, {"id": "4", "name": ""}),
    location=MapLocation(
        vacuum_position={"x": -1000, "y": 200, "a": 90},
        vacuum_room="9",
        charger_position={"x": 0, "y": 0, "a": None},
        cleaned_path={"9": 1.5},
        path=[[0, 0, 1500, 0]],
    ),
)
OLD = VacuumMap(png=b"OLD")
DEVICE = XiaomiCloudDevice("did-1", "Vacuum", D109GL.model, "0" * 32, "de")


@pytest.fixture
def state_coordinator():
    return SimpleNamespace(data=VacuumState(map_obj_name="0/abc"), spec=D109GL)


@pytest.fixture
def cloud():
    cloud = MagicMock(device=DEVICE)
    cloud.async_get_map_bytes = AsyncMock(return_value=b"BIN")
    return cloud


@pytest.fixture
def renderer():
    renderer = MagicMock()
    renderer.render_map.return_value = SimpleNamespace(
        png=b"FAKEPNG",
        map_data=SimpleNamespace(
            width=115,
            height=241,
            origin_x=-2750.0,
            origin_y=-7800.0,
            resolution=50.0,
            pixels=bytes([9]) * (115 * 241),
            vacuum=MapPoint(-1000.4, 200.0, 90.2),
            charger=MapPoint(0.0, 0.0),
            path=(MapPoint(0.0, 0.0), MapPoint(1500.0, 0.0)),
            segments=SEGMENTS,
        ),
        coordinates=COORDINATES,
    )
    return renderer


@pytest.fixture
def coordinator(hass, state_coordinator, cloud, renderer):
    coordinator = XiaomiVacuumMapCoordinator(
        hass,
        MagicMock(),
        cloud=cloud,
        state_coordinator=state_coordinator,
        store=MagicMock(),
    )
    coordinator._renderer = renderer
    coordinator.data = OLD
    # The refresh is handed to the (mocked) entry as a background task.
    coordinator.async_request_refresh = MagicMock()
    return coordinator


async def test_a_map_is_drawn_with_its_geometry_and_rooms(coordinator, renderer):
    assert await coordinator._async_update_data() == DRAWN
    # The SDK owns the `xiaomi.` -> `mi.` key normalization; the coordinator
    # hands over the full model string and the blob untouched.
    renderer.render_map.assert_called_once_with(
        b"BIN", model="xiaomi.vacuum.d109gl", device_id="did-1"
    )
    # RenderOptions.border is an int; CoordinateSystem widens it to float.
    assert isinstance(DRAWN.calibration["border"], int)


async def test_the_same_map_is_not_drawn_again(coordinator, renderer):
    await coordinator._async_update_data()
    coordinator.data = DRAWN
    assert await coordinator._async_update_data() is DRAWN
    renderer.render_map.assert_called_once()


@pytest.mark.parametrize("state", [None, VacuumState()])
async def test_without_the_name_of_a_map_nothing_is_asked(
    coordinator, state_coordinator, cloud, state
):
    """There is no state at all while the robot is offline since the start."""
    state_coordinator.data = state
    assert await coordinator._async_update_data() is OLD
    cloud.async_get_map_bytes.assert_not_called()


async def test_without_the_vacuum_of_the_account_nothing_is_asked(coordinator, cloud):
    cloud.device = None
    assert await coordinator._async_update_data() is OLD
    cloud.async_get_map_bytes.assert_not_called()


async def test_a_map_is_stored_only_when_it_changed(coordinator, cloud):
    save = coordinator._store.async_schedule_save
    coordinator.data = await coordinator._async_update_data()
    save.assert_called_once_with(DRAWN)
    # The vacuum uploads it again with another date, and it looks the same.
    cloud.async_get_map_bytes.return_value = b"BIN2"
    assert await coordinator._async_update_data() == DRAWN
    save.assert_called_once()


async def test_a_map_that_is_not_there_keeps_the_last_one(coordinator, cloud):
    cloud.async_get_map_bytes.return_value = None
    assert await coordinator._async_update_data() is OLD


async def test_a_map_still_being_built_keeps_the_last_one(coordinator, renderer):
    renderer.render_map.side_effect = MapParseError("no map image")
    assert await coordinator._async_update_data() is OLD


async def test_a_map_that_failed_is_drawn_in_the_next_poll(coordinator, renderer):
    """A blob that does not decrypt is a real failure, not a map seen before."""
    renderer.render_map.side_effect = MapDecryptError("bad key")
    with pytest.raises(UpdateFailed) as raised:
        await coordinator._async_update_data()
    assert raised.value.translation_key == "map_update_failed"
    renderer.render_map.side_effect = None
    assert await coordinator._async_update_data() == DRAWN


async def test_a_cloud_that_is_down_is_not_an_error(coordinator, cloud):
    cloud.async_get_map_bytes.side_effect = XiaomiCloudConnectionError("down")
    with pytest.raises(UpdateFailedUnreachable):
        await coordinator._async_update_data()


async def test_a_lost_session_asks_for_a_sign_in_and_keeps_the_map(
    hass, coordinator, cloud
):
    cloud.async_get_map_bytes.side_effect = XiaomiCloudAuthError("HTTP 426")
    assert await coordinator._async_update_data() is OLD
    coordinator.config_entry.async_start_reauth.assert_called_once_with(hass)


async def test_the_pace_follows_the_cleaning_job(coordinator, state_coordinator):
    tasks = coordinator.config_entry.async_create_background_task
    assert coordinator.update_interval == IDLE_INTERVAL

    state_coordinator.data = VacuumState(status=CHARGED)
    coordinator.async_follow_cleaning_job()
    assert coordinator.update_interval == IDLE_INTERVAL
    tasks.assert_not_called()

    state_coordinator.data = VacuumState(status=SWEEPING)
    coordinator.async_follow_cleaning_job()
    assert coordinator.update_interval == CLEANING_INTERVAL
    tasks.assert_called_once()

    state_coordinator.data = VacuumState(status=CHARGED)
    coordinator.async_follow_cleaning_job()
    assert coordinator.update_interval == IDLE_INTERVAL
    assert tasks.call_count == 2


@pytest.mark.parametrize("state", [None, VacuumState(status=GO_WASH), VacuumState()])
async def test_a_state_that_tells_nothing_keeps_the_pace(
    coordinator, state_coordinator, state
):
    state_coordinator.data = VacuumState(status=SWEEPING)
    coordinator.async_follow_cleaning_job()
    state_coordinator.data = state
    coordinator.async_follow_cleaning_job()
    assert coordinator.update_interval == CLEANING_INTERVAL
    coordinator.config_entry.async_create_background_task.assert_called_once()


@pytest.mark.parametrize("model", sorted(MODELS))
async def test_every_model_follows_its_cleaning_job(
    coordinator, state_coordinator, model
):
    spec = state_coordinator.spec = MODELS[model]
    codes = {signal: code for code, signal in spec.cleaning_job_signals.items()}
    state_coordinator.data = VacuumState(status=codes[CleaningJobSignal.IN_PROGRESS])
    coordinator.async_follow_cleaning_job()
    assert coordinator.update_interval == CLEANING_INTERVAL
    state_coordinator.data = VacuumState(status=codes[CleaningJobSignal.FINISHED])
    coordinator.async_follow_cleaning_job()
    assert coordinator.update_interval == IDLE_INTERVAL


async def test_the_task_status_decides_on_the_models_that_publish_it(
    coordinator, state_coordinator
):
    state_coordinator.spec = C102GL
    # X20+ status 6 (charging) is reported both mid-job and after it.
    state_coordinator.data = VacuumState(status=6, task_status=1)
    coordinator.async_follow_cleaning_job()
    assert coordinator.update_interval == CLEANING_INTERVAL
    state_coordinator.data = VacuumState(status=6, task_status=0)
    coordinator.async_follow_cleaning_job()
    assert coordinator.update_interval == IDLE_INTERVAL

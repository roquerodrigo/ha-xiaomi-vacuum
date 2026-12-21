from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.xiaomi_vacuum.api import (
    XiaomiVacuumApiClientCommunicationError,
    XiaomiVacuumApiClientError,
)
from custom_components.xiaomi_vacuum.const import CONF_HOST, DOMAIN
from custom_components.xiaomi_vacuum.coordinator import (
    CLEANING_UPDATE_INTERVAL,
    UPDATE_INTERVAL,
    XiaomiVacuumDataUpdateCoordinator,
)
from custom_components.xiaomi_vacuum.repairs import async_raise_cannot_connect
from custom_components.xiaomi_vacuum.spec import (
    B108GL,
    C102GL,
    D109GL,
    OV71GL,
    FaultIdsReading,
)


def _live_fault_code_ids(raw, ignored, notices=frozenset()):
    return FaultIdsReading().live_code({"fault_ids": raw}, ignored, notices)


def _fake_entry(client_mock=None, spec=D109GL):
    runtime = type("R", (), {"client": client_mock, "spec": spec})()
    # `async_on_unload` is invoked by DataUpdateCoordinator.__init__ when a
    # config_entry is passed; a no-op is enough for these unit tests.
    # entry_id/title/data feed the cannot_connect repair issue helpers.
    return type(
        "E",
        (),
        {
            "runtime_data": runtime,
            "async_on_unload": lambda *_: None,
            "entry_id": "test-entry",
            "title": "Vacuum",
            "data": {CONF_HOST: "192.168.1.50"},
        },
    )()


def _coord_with_client(hass, client_mock, spec=D109GL):
    entry = _fake_entry(client_mock, spec=spec)
    return XiaomiVacuumDataUpdateCoordinator(hass=hass, config_entry=entry)


def test_update_interval_is_30s():
    assert timedelta(seconds=30) == UPDATE_INTERVAL


def test_init_sets_domain_name(hass):
    coord = XiaomiVacuumDataUpdateCoordinator(hass=hass, config_entry=_fake_entry())
    assert coord.name == DOMAIN


async def test_async_update_data_returns_state(hass, sample_state):
    client = type("C", (), {"async_get_state": AsyncMock(return_value=sample_state)})()
    coord = _coord_with_client(hass, client)
    result = await coord._async_update_data()
    assert result == sample_state


def test_live_fault_code_ids_zero_when_no_active_fault():
    assert _live_fault_code_ids('{"ts": 1, "fault": [0]}', frozenset()) == 0


def test_live_fault_code_ids_zero_when_fault_list_is_empty():
    """A healthy S40 Pro publishes an empty list rather than ``[0]``."""
    assert _live_fault_code_ids('{"ts": 1789918756, "fault": []}', frozenset()) == 0


def test_live_fault_code_ids_returns_active_code():
    assert _live_fault_code_ids('{"ts": 1, "fault": [210009]}', frozenset()) == 210009


def test_live_fault_code_ids_none_without_fault_ids():
    assert _live_fault_code_ids(None, frozenset()) is None


def test_live_fault_code_ids_none_on_bad_json():
    assert _live_fault_code_ids("not json", frozenset()) is None


def test_live_fault_code_ids_skips_ignored_codes():
    """A model's phantom fault must not be reported as an active fault."""
    raw = '{"ts": 1, "fault": [100027]}'
    assert _live_fault_code_ids(raw, frozenset({100027})) == 0


def test_live_fault_code_ids_keeps_real_code_alongside_ignored_one():
    raw = '{"ts": 1, "fault": [100027, 210009]}'
    assert _live_fault_code_ids(raw, frozenset({100027})) == 210009


def test_live_fault_code_ids_prefers_real_fault_over_notice():
    raw = '{"ts": 1, "fault": [210020, 210009]}'
    assert _live_fault_code_ids(raw, frozenset(), frozenset({210020})) == 210009


def test_live_fault_code_ids_reports_a_lone_notice():
    raw = '{"ts": 1, "fault": [210020]}'
    assert _live_fault_code_ids(raw, frozenset(), frozenset({210020})) == 210020


def test_s40_pro_ignores_the_phantom_sewage_tank_fault():
    """The S40 Pro has no sewage tank, so 100027 is never a real fault."""
    assert 100027 in OV71GL.ignored_fault_codes
    assert 100027 not in D109GL.ignored_fault_codes


def test_s40_pro_treats_the_recharge_fault_as_a_notice():
    """100002 was observed on an S40 Pro only, so the X20 Max does not get it."""
    assert 100002 in OV71GL.notice_fault_codes
    assert 100002 not in D109GL.notice_fault_codes


async def test_async_update_data_drops_phantom_fault_for_s40_pro(hass):
    """A docked S40 Pro reporting only 100027 must not land in ERROR."""
    state = {"status": 9, "fault_ids": '{"ts": 1, "fault": [100027]}'}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client, spec=OV71GL)
    result = await coord._async_update_data()
    assert result["fault"] == 0


async def test_async_update_data_derives_fault_from_fault_ids(hass):
    state = {"fault_ids": '{"ts": 1, "fault": [0]}'}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    result = await coord._async_update_data()
    assert result["fault"] == 0


async def test_async_update_data_raises_update_failed_on_api_error(hass):
    client = type(
        "C",
        (),
        {"async_get_state": AsyncMock(side_effect=XiaomiVacuumApiClientError("oops"))},
    )()
    coord = _coord_with_client(hass, client)
    with pytest.raises(UpdateFailed):
        await coord._async_update_data()


async def test_update_failure_creates_repair_issue(hass):
    client = type(
        "C",
        (),
        {
            "async_get_state": AsyncMock(
                side_effect=XiaomiVacuumApiClientCommunicationError("off")
            )
        },
    )()
    coord = _coord_with_client(hass, client)
    with pytest.raises(UpdateFailed):
        await coord._async_update_data()
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, "cannot_connect_test-entry") is not None


async def test_non_communication_error_does_not_create_repair_issue(hass):
    client = type(
        "C",
        (),
        {"async_get_state": AsyncMock(side_effect=XiaomiVacuumApiClientError("bug"))},
    )()
    coord = _coord_with_client(hass, client)
    with pytest.raises(UpdateFailed):
        await coord._async_update_data()
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, "cannot_connect_test-entry") is None


async def test_update_success_clears_repair_issue(hass, sample_state):
    client = type("C", (), {"async_get_state": AsyncMock(return_value=sample_state)})()
    coord = _coord_with_client(hass, client)
    async_raise_cannot_connect(hass, coord.config_entry)
    await coord._async_update_data()
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, "cannot_connect_test-entry") is None


def test_live_fault_code_ids_none_on_non_dict_json():
    # A JSON array has no `.get`, exercising the AttributeError branch.
    assert _live_fault_code_ids("[1, 2, 3]", frozenset()) is None


async def test_enrich_fault_text_adds_localized_text(hass):
    state = {"fault_ids": '{"ts": 1, "fault": [210009]}'}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    cloud = type(
        "Cloud",
        (),
        {"async_fault_text": AsyncMock(return_value="Cannot return to dock")},
    )()
    coord.cloud = cloud
    result = await coord._async_update_data()
    assert result["fault"] == 210009
    assert result["fault_text"] == "Cannot return to dock"


async def test_enrich_fault_text_starts_reauth_when_session_rejected(hass):
    from unittest.mock import MagicMock

    from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError

    state = {"fault_ids": '{"ts": 1, "fault": [210009]}'}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    coord.config_entry.async_start_reauth = MagicMock()
    coord.cloud = type(
        "Cloud",
        (),
        {"async_fault_text": AsyncMock(side_effect=XiaomiCloudAuthError("401"))},
    )()
    result = await coord._async_update_data()
    assert result["fault"] == 210009
    assert "fault_text" not in result
    coord.config_entry.async_start_reauth.assert_called_once_with(hass)


async def test_enrich_fault_text_noop_without_cloud(hass):
    state = {"fault_ids": '{"ts": 1, "fault": [210009]}'}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    coord.cloud = None
    result = await coord._async_update_data()
    assert "fault_text" not in result


async def test_enrich_fault_text_noop_when_code_zero(hass):
    state = {"fault_ids": '{"ts": 1, "fault": [0]}'}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    fault_text = AsyncMock(return_value="should not be called")
    coord.cloud = type("Cloud", (), {"async_fault_text": fault_text})()
    result = await coord._async_update_data()
    assert "fault_text" not in result
    fault_text.assert_not_awaited()


async def test_enrich_fault_text_noop_when_text_missing(hass):
    state = {"fault_ids": '{"ts": 1, "fault": [210009]}'}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    coord.cloud = type(
        "Cloud", (), {"async_fault_text": AsyncMock(return_value=None)}
    )()
    result = await coord._async_update_data()
    assert "fault_text" not in result


async def test_b108_derives_fault_from_simple_uint32(hass):
    """S20+ reads the plain fault property as an int."""
    state = {"fault": 0}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client, spec=B108GL)
    result = await coord._async_update_data()
    assert result["fault"] == 0


async def test_b108_simple_fault_reports_nonzero_code(hass):
    state = {"fault": 210009}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client, spec=B108GL)
    result = await coord._async_update_data()
    assert result["fault"] == 210009


def _fault_text_cloud(text):
    return type("Cloud", (), {"async_fault_text": AsyncMock(return_value=text)})()


async def test_last_fault_gets_its_localized_text(hass):
    state = {"fault_ids": '{"ts": 1, "fault": [0]}', "last_fault": 210030}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    coord.cloud = _fault_text_cloud("Clean water tank low")
    result = await coord._async_update_data()
    assert result["fault"] == 0
    assert result["last_fault_text"] == "Clean water tank low"


async def test_last_fault_zero_queries_no_text(hass):
    state = {"fault_ids": '{"ts": 1, "fault": [0]}', "last_fault": 0}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    coord.cloud = _fault_text_cloud("should not be called")
    result = await coord._async_update_data()
    assert "last_fault_text" not in result
    coord.cloud.async_fault_text.assert_not_awaited()


async def test_a_new_last_fault_is_logged_even_when_already_cleared(hass, caplog):
    state = {"fault_ids": '{"ts": 2, "fault": [0]}', "last_fault": 210030}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    coord.cloud = _fault_text_cloud("Clean water tank low")
    coord.data = {"status": 2, "last_fault": 100010}
    await coord._async_update_data()
    assert "Vacuum raised fault 210030: Clean water tank low" in caplog.text


async def test_a_new_last_fault_without_text_is_logged(hass, caplog):
    state = {"last_fault": 320036}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    coord.data = {"status": 2, "last_fault": 100010}
    await coord._async_update_data()
    assert "Vacuum raised fault 320036: no text from the Xiaomi cloud" in caplog.text


@pytest.mark.parametrize(
    ("previous", "current"),
    [
        pytest.param(None, 210030, id="first poll"),
        pytest.param(210030, 210030, id="unchanged"),
        pytest.param(210030, 0, id="reset to zero"),
        pytest.param(210030, None, id="unreadable"),
    ],
)
async def test_last_fault_is_not_logged_without_a_new_code(
    hass, caplog, previous, current
):
    state = {"last_fault": current}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    coord.data = None if previous is None else {"status": 2, "last_fault": previous}
    await coord._async_update_data()
    assert "Vacuum raised fault" not in caplog.text


def test_cleaning_update_interval_is_10s():
    assert timedelta(seconds=10) == CLEANING_UPDATE_INTERVAL


async def test_polls_faster_while_a_job_runs_and_slows_down_after(hass):
    state = {"status": 4}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    await coord._async_update_data()
    assert coord.update_interval == CLEANING_UPDATE_INTERVAL
    state["status"] = 2
    await coord._async_update_data()
    assert coord.update_interval == UPDATE_INTERVAL


async def test_an_inconclusive_status_keeps_the_job_cadence(hass):
    """The dock washing the mop (go_wash) neither starts nor ends a job."""
    state = {"status": 4}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client)
    await coord._async_update_data()
    state["status"] = 7
    await coord._async_update_data()
    assert coord.update_interval == CLEANING_UPDATE_INTERVAL


async def test_a_task_status_model_polls_faster_while_its_task_runs(hass):
    state = {"status": 1, "task_status": 1}
    client = type("C", (), {"async_get_state": AsyncMock(return_value=state)})()
    coord = _coord_with_client(hass, client, spec=C102GL)
    await coord._async_update_data()
    assert coord.update_interval == CLEANING_UPDATE_INTERVAL

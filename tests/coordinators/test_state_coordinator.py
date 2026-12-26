import asyncio
from dataclasses import replace
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import (
    UpdateFailed,
    UpdateFailedUnreachable,
)
from pytest_homeassistant.common import MockConfigEntry

from custom_components.xiaomi_vacuum.api import (
    XiaomiVacuumApiClientCommunicationError,
    XiaomiVacuumApiClientError,
)
from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError
from custom_components.xiaomi_vacuum.const import DOMAIN
from custom_components.xiaomi_vacuum.coordinators import XiaomiVacuumStateCoordinator
from custom_components.xiaomi_vacuum.issues import async_create_cannot_connect_issue
from custom_components.xiaomi_vacuum.models import VacuumState, XiaomiVacuumDeviceInfo
from custom_components.xiaomi_vacuum.spec import B108GL, C102GL, D109GL

INFO = XiaomiVacuumDeviceInfo("xiaomi.vacuum.d109gl", None, None, None)
IDLE_INTERVAL = timedelta(seconds=30)
CLEANING_INTERVAL = timedelta(seconds=10)
HEALTHY = VacuumState(status=2, fault=0)


@pytest.fixture
def entry(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, entry_id="e1", title="Vacuum", data={"host": "192.0.2.1"}
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def client():
    return MagicMock(async_get_state=AsyncMock(return_value=HEALTHY))


@pytest.fixture
def coordinator(hass, entry, client):
    return XiaomiVacuumStateCoordinator(
        hass, entry, client=client, spec=D109GL, device_info=INFO, is_identified=True
    )


@pytest.fixture
def cloud(coordinator):
    """The account of the entry, which knows the text of one fault."""
    texts = {}

    async def ask(code):
        await asyncio.sleep(0)
        texts.update({210030: "Clean water tank low"})
        return texts.get(code)

    coordinator.cloud = MagicMock(
        known_fault_text=texts.get, async_fault_text=AsyncMock(side_effect=ask)
    )
    return coordinator.cloud


def _issue(hass):
    return ir.async_get(hass).async_get_issue(DOMAIN, "cannot_connect_e1")


async def test_it_is_built_for_its_entry_at_the_pace_of_a_parked_vacuum(
    coordinator, entry
):
    assert coordinator.config_entry is entry
    assert coordinator.update_interval == IDLE_INTERVAL


async def test_a_poll_returns_the_state_and_withdraws_the_issue(
    hass, coordinator, entry
):
    async_create_cannot_connect_issue(hass, entry)
    assert await coordinator._async_update_data() == HEALTHY
    assert _issue(hass) is None


async def test_a_vacuum_that_does_not_answer_is_an_issue(hass, coordinator, client):
    client.async_get_state.side_effect = XiaomiVacuumApiClientCommunicationError("off")
    # It is logged as information: a robot that is off is not an error.
    with pytest.raises(UpdateFailedUnreachable) as raised:
        await coordinator._async_update_data()
    assert raised.value.translation_key == "update_failed"
    assert raised.value.translation_placeholders == {"error": "off"}
    assert _issue(hass) is not None


async def test_any_other_failure_does_not_point_at_the_network(
    hass, coordinator, client
):
    client.async_get_state.side_effect = XiaomiVacuumApiClientError("bug")
    with pytest.raises(UpdateFailed) as raised:
        await coordinator._async_update_data()
    assert not isinstance(raised.value, UpdateFailedUnreachable)
    assert _issue(hass) is None


async def test_the_poll_after_a_failed_one_recovers(coordinator, client):
    client.async_get_state.side_effect = XiaomiVacuumApiClientCommunicationError("off")
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    client.async_get_state.side_effect = None
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.data == HEALTHY


async def test_the_pace_follows_the_cleaning_job(coordinator, client):
    client.async_get_state.return_value = VacuumState(status=4)
    await coordinator.async_refresh()
    assert coordinator.update_interval == CLEANING_INTERVAL
    # The dock washing the mop (go_wash) neither starts nor ends a job.
    client.async_get_state.return_value = VacuumState(status=7)
    await coordinator.async_refresh()
    assert coordinator.update_interval == CLEANING_INTERVAL
    client.async_get_state.return_value = VacuumState(status=2)
    await coordinator.async_refresh()
    assert coordinator.update_interval == IDLE_INTERVAL


async def test_the_pace_follows_the_task_of_the_models_that_have_one(
    coordinator, client
):
    coordinator.spec = C102GL
    client.async_get_state.return_value = VacuumState(status=1, task_status=1)
    await coordinator.async_refresh()
    assert coordinator.update_interval == CLEANING_INTERVAL


async def test_a_new_fault_is_logged(coordinator, client, caplog):
    await coordinator.async_refresh()
    client.async_get_state.return_value = replace(HEALTHY, fault=210017)
    await coordinator.async_refresh()
    assert "Vacuum raised fault 210017: no text from the Xiaomi cloud" in caplog.text


@pytest.mark.parametrize(
    ("previous", "fault"),
    [
        pytest.param(210030, 210030, id="unchanged"),
        pytest.param(210030, 0, id="cleared"),
        pytest.param(210030, None, id="unreadable"),
        pytest.param(None, 210030, id="unreadable before"),
    ],
)
async def test_a_fault_is_not_logged_without_a_new_code(
    coordinator, client, caplog, previous, fault
):
    client.async_get_state.return_value = replace(HEALTHY, fault=previous)
    # The first poll tells what was already there, not what is new.
    await coordinator.async_refresh()
    client.async_get_state.return_value = replace(HEALTHY, fault=fault)
    await coordinator.async_refresh()
    assert "Vacuum raised fault" not in caplog.text


async def test_a_model_without_the_last_fault_sensor_logs_no_fault(
    coordinator, client, caplog
):
    coordinator.spec = B108GL
    await coordinator.async_refresh()
    client.async_get_state.return_value = replace(HEALTHY, fault=9)
    await coordinator.async_refresh()
    assert "Vacuum raised fault" not in caplog.text


async def test_the_text_of_a_fault_comes_after_its_code(
    hass, coordinator, client, cloud, caplog
):
    await coordinator.async_refresh()
    client.async_get_state.return_value = replace(HEALTHY, fault=210030)
    listener = MagicMock()
    unsubscribe = coordinator.async_add_listener(listener)
    await coordinator.async_refresh()
    assert coordinator.data.fault == 210030
    assert coordinator.data.fault_text is None
    await hass.async_block_till_done(wait_background_tasks=True)
    assert coordinator.data.fault_text == "Clean water tank low"
    assert listener.call_count == 2
    # The log has the text, and tells the fault once.
    assert caplog.text.count("Vacuum raised fault 210030: Clean water tank low") == 1

    # From then on it is there with the code, and nothing is asked.
    await coordinator.async_refresh()
    assert coordinator.data.fault_text == "Clean water tank low"
    assert listener.call_count == 2
    cloud.async_fault_text.assert_awaited_once()
    unsubscribe()


async def test_the_text_of_a_fault_that_is_gone_is_not_shown(
    hass, coordinator, client, cloud
):
    client.async_get_state.return_value = replace(HEALTHY, fault=210030)
    await coordinator.async_refresh()
    client.async_get_state.return_value = replace(HEALTHY, fault=210017)
    await coordinator.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert coordinator.data == replace(HEALTHY, fault=210017)


async def test_a_healthy_vacuum_asks_the_account_nothing(hass, coordinator, cloud):
    await coordinator.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    cloud.async_fault_text.assert_not_awaited()


async def test_a_lost_session_does_not_fail_the_poll(
    hass, coordinator, client, cloud, entry
):
    cloud.async_fault_text.side_effect = XiaomiCloudAuthError("HTTP 426")
    client.async_get_state.return_value = replace(HEALTHY, fault=210030)
    with patch.object(MockConfigEntry, "async_start_reauth") as start_reauth:
        await coordinator.async_refresh()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert coordinator.last_update_success
    start_reauth.assert_called_once_with(hass)


async def test_an_identity_the_vacuum_does_not_tell_does_not_fail_the_poll(
    coordinator, client
):
    coordinator._is_identified = False
    client.async_get_info = AsyncMock(side_effect=XiaomiVacuumApiClientError("busy"))
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.device_info is INFO


async def test_a_fault_that_is_gone_still_gets_its_text(
    hass, coordinator, client, cloud
):
    """For the sensor of the last fault: its message may arrive minutes later."""
    texts = {}
    cloud.known_fault_text = texts.get
    cloud.async_fault_text = AsyncMock(return_value=None)
    client.async_get_state.return_value = replace(HEALTHY, fault=210030)
    await coordinator.async_refresh()
    client.async_get_state.return_value = HEALTHY
    await hass.async_block_till_done(wait_background_tasks=True)
    await coordinator.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert cloud.async_fault_text.await_count == 2
    assert cloud.async_fault_text.await_args.args == (210030,)
    texts[210030] = "Clean water tank low"
    await coordinator.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert cloud.async_fault_text.await_count == 2


async def test_a_model_without_a_last_fault_forgets_the_ones_that_are_gone(
    hass, coordinator, client, cloud
):
    coordinator.spec = B108GL
    cloud.async_fault_text = AsyncMock(return_value=None)
    client.async_get_state.return_value = replace(HEALTHY, fault=210030)
    await coordinator.async_refresh()
    client.async_get_state.return_value = HEALTHY
    await hass.async_block_till_done(wait_background_tasks=True)
    await coordinator.async_refresh()
    cloud.async_fault_text.assert_awaited_once()

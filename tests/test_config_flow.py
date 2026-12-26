"""The flows, against a Xiaomi account and vacuums that answer like the real ones."""

import asyncio
from unittest.mock import patch

import pytest
import requests
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.loader import async_get_dhcp
from xiaomi_vacuum_sdk import MiotConnectionError, MiotDeviceError
from xiaomi_vacuum_sdk.miot.transport import MiotTransport

from custom_components.xiaomi_vacuum import config_flow
from custom_components.xiaomi_vacuum.const import DOMAIN

from .installation import installed_entry
from .vacuum_device import FakeVacuum, connected
from .xiaomi_cloud import USER_ID, FakeXiaomiCloud, RequestGate, online

OFFLINE = MiotConnectionError("no response")


@pytest.fixture
def vacuum() -> FakeVacuum:
    return FakeVacuum("xiaomi.vacuum.d109gl")


@pytest.fixture
def other_vacuum() -> FakeVacuum:
    return FakeVacuum("xiaomi.vacuum.b108gl")


@pytest.fixture
def cloud(vacuum, other_vacuum) -> FakeXiaomiCloud:
    cloud = FakeXiaomiCloud(vacuum)
    cloud.tokens[other_vacuum.device_id] = "cd" * 16
    with connected(vacuum, other_vacuum), online(cloud):
        yield cloud


@pytest.fixture
async def loaded_entry(hass, vacuum, cloud):
    entry = installed_entry(vacuum)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    cloud.requests.clear()
    return entry


@pytest.fixture(autouse=True)
async def unload(hass):
    yield
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        await hass.config_entries.async_unload(entry.entry_id)


async def _answer(hass, result, user_input=None):
    """Answer a step, and wait for the scan of the code when it leads to one."""
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input if user_input is not None else {}
    )
    while result["type"] is FlowResultType.SHOW_PROGRESS:
        await hass.async_block_till_done()
        result = await hass.config_entries.flow.async_configure(result["flow_id"])
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


def _list_without_mac(vacuum) -> str:
    """Make the account list a vacuum without its MAC address, which it still tells."""
    mac, vacuum.mac = vacuum.mac, None
    answer = vacuum.answer

    def with_its_mac(transport, method, params):
        reply = answer(transport, method, params)
        return {**reply, "mac": mac} if method == "miIO.info" else reply

    vacuum.answer = with_its_mac
    return mac


async def _start(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )


async def _add(hass, region="de"):
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    return await _answer(hass, result, {"cloud_country": region})


async def test_the_only_vacuum_of_the_account_is_added(hass, vacuum, cloud):
    result = await _add(hass)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == vacuum.name
    assert result["result"].unique_id == vacuum.mac
    data = dict(result["data"])
    assert data.pop("cloud_device_id")
    assert data == {
        "host": vacuum.host,
        "token": "0" * 32,
        "name": vacuum.name,
        "cloud_country": "de",
        "cloud_ssecurity": cloud.ssecurity,
        "cloud_service_token": cloud.service_token,
        "cloud_user_id": USER_ID,
        "cloud_pass_token": cloud.pass_token,
    }
    assert result["result"].state is ConfigEntryState.LOADED
    # Only the ones of the entry stay open.
    assert len(vacuum.open_endpoints) == 1
    assert len(cloud.open_sessions) == 1


async def test_the_qr_code_is_shown_until_it_is_scanned(hass, cloud):
    cloud.scanned.clear()
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"cloud_country": "de"}
    )
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    assert result["progress_action"] == "waiting_for_scan"
    image = result["description_placeholders"]["qr_image"]
    assert image.startswith("data:image/png;base64,")
    cloud.scanned.set()
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    ("purpose", "error"), [("qr_start", "qr_not_started"), ("scan", "qr_not_scanned")]
)
async def test_a_code_that_failed_can_be_asked_again(hass, cloud, purpose, error):
    cloud.failures[purpose] = 500
    result = await _add(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "qr_failed"
    assert result["errors"] == {"base": error}
    # Each code is asked by a person, never by a loop.
    assert cloud.requests["qr_start"] == 1

    cloud.failures.clear()
    result = await _answer(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_one_of_several_vacuums_is_chosen(hass, cloud, other_vacuum):
    cloud.vacuums.append(other_vacuum)
    result = await _add(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "discover"
    result = await _answer(hass, result, {"device": other_vacuum.device_id})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["host"] == other_vacuum.host


async def test_a_vacuum_with_a_spec_and_another_prefix_is_offered(hass, cloud):
    """The first-generation Mi Robot Vacuum is a rockrobo model."""
    robot = FakeVacuum("rockrobo.vacuum.v1")
    cloud.vacuums = [robot]
    with connected(robot):
        result = await _add(hass)
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["data"]["name"] == robot.name
        await hass.config_entries.async_unload(result["result"].entry_id)


async def test_an_account_without_a_vacuum(hass, cloud, vacuum):
    cloud.vacuums = []
    assert (await _add(hass))["reason"] == "no_vacuum_found"
    vacuum.model = "yeelink.light.color1"
    cloud.vacuums = [vacuum]
    assert (await _add(hass))["reason"] == "no_vacuum_in_account"


async def test_an_account_that_cannot_be_listed(hass, cloud):
    cloud.failures["homes"] = requests.ConnectionError("no route")
    assert (await _add(hass))["reason"] == "cloud_list_failed"


async def test_a_vacuum_without_an_address(hass, cloud, vacuum):
    vacuum.host = None
    assert (await _add(hass))["reason"] == "no_local_ip"


@pytest.mark.parametrize("failure", [OFFLINE, OSError(113, "No route to host")])
async def test_a_vacuum_that_does_not_answer(hass, cloud, vacuum, failure):
    vacuum.failures[None] = failure
    assert (await _add(hass))["reason"] == "local_unreachable"
    assert not vacuum.open_endpoints
    assert not cloud.open_sessions


async def test_a_vacuum_that_answers_with_an_error(hass, cloud, vacuum):
    vacuum.failures[None] = MiotDeviceError("miIO.info", -30001, "busy")
    assert (await _add(hass))["reason"] == "local_probe_failed"


async def test_a_vacuum_is_not_added_twice(hass, loaded_entry):
    assert (await _add(hass))["reason"] == "already_configured"


async def test_the_mac_of_the_vacuum_is_its_identity(hass, cloud, vacuum):
    """The account may list it without one, or with another."""
    mac = _list_without_mac(vacuum)
    result = await _add(hass)
    assert result["result"].unique_id == mac


async def test_reauth_renews_the_session_and_nothing_else(hass, loaded_entry, cloud):
    before = dict(loaded_entry.data)
    result = await loaded_entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    result = await _answer(hass, result)
    assert result["reason"] == "reauth_successful"
    changed = {key for key, value in loaded_entry.data.items() if before[key] != value}
    assert changed == {
        "cloud_ssecurity",
        "cloud_service_token",
        "cloud_pass_token",
        "cloud_device_id",
    }
    assert loaded_entry.data["cloud_pass_token"] == cloud.pass_token
    assert loaded_entry.state is ConfigEntryState.LOADED


async def test_reconfigure_reuses_the_session(hass, loaded_entry, cloud, vacuum):
    cloud.region = "us"
    vacuum.host = "192.0.2.77"
    result = await loaded_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    result = await _answer(hass, result, {"cloud_country": "us"})
    assert result["reason"] == "reconfigure_successful"
    assert loaded_entry.data["cloud_country"] == "us"
    assert loaded_entry.data["host"] == "192.0.2.77"
    # What the setup learned before stays.
    assert loaded_entry.data["device_info"]["model"] == vacuum.model
    assert not cloud.requests["qr_start"]
    assert not cloud.sign_ins


async def test_reconfigure_with_a_lost_session_shows_a_code(hass, loaded_entry, cloud):
    cloud.expire_service_token()
    cloud.pass_token = "replaced"
    result = await loaded_entry.start_reconfigure_flow(hass)
    result = await _answer(hass, result, {"cloud_country": "de"})
    assert result["reason"] == "reconfigure_successful"
    assert cloud.requests["qr_start"] == 1
    assert loaded_entry.data["cloud_service_token"] == cloud.service_token


async def test_reconfigure_does_not_take_another_vacuum(
    hass, loaded_entry, cloud, other_vacuum
):
    before = dict(loaded_entry.data)
    cloud.vacuums = [other_vacuum]
    result = await loaded_entry.start_reconfigure_flow(hass)
    result = await _answer(hass, result, {"cloud_country": "de"})
    assert result["reason"] == "unique_id_mismatch"
    assert dict(loaded_entry.data) == before


async def test_reauth_with_an_account_without_the_vacuum_is_told(
    hass, loaded_entry, cloud, other_vacuum
):
    before = dict(loaded_entry.data)
    vacuums, cloud.vacuums = cloud.vacuums, [other_vacuum]
    cloud.user_id = "1000000002"
    result = await loaded_entry.start_reauth_flow(hass)
    result = await _answer(hass, result)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["errors"] == {"base": "wrong_account"}
    assert dict(loaded_entry.data) == before

    cloud.vacuums = vacuums
    cloud.user_id = USER_ID
    result = await _answer(hass, result)
    assert result["reason"] == "reauth_successful"
    assert cloud.requests["qr_start"] == 2


async def test_reauth_with_another_account_that_has_the_vacuum(
    hass, loaded_entry, cloud
):
    """Such as the one of the person it is shared with."""
    cloud.user_id = "1000000002"
    result = await loaded_entry.start_reauth_flow(hass)
    result = await _answer(hass, result)
    assert result["reason"] == "reauth_successful"
    assert loaded_entry.data["cloud_user_id"] == "1000000002"


async def test_reauth_with_another_account_that_cannot_be_read(
    hass, loaded_entry, cloud
):
    before = dict(loaded_entry.data)
    cloud.user_id = "1000000002"
    cloud.failures["homes"] = 500
    result = await loaded_entry.start_reauth_flow(hass)
    result = await _answer(hass, result)
    assert result["reason"] == "cloud_list_failed"
    assert dict(loaded_entry.data) == before


async def test_reconfigure_signs_in_with_another_account(hass, loaded_entry, cloud):
    cloud.user_id = "1000000002"
    result = await loaded_entry.start_reconfigure_flow(hass)
    result = await _answer(hass, result, {"cloud_country": "de", "sign_in": True})
    assert result["reason"] == "reconfigure_successful"
    assert loaded_entry.data["cloud_user_id"] == "1000000002"
    assert cloud.requests["qr_start"] == 1


async def test_reconfigure_an_entry_that_never_had_an_account(hass, vacuum, cloud):
    entry = installed_entry(
        vacuum,
        without=("cloud_country", "cloud_ssecurity", "cloud_device", "cloud_user_id"),
    )
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    result = await _answer(hass, result, {"cloud_country": "de"})
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["cloud_ssecurity"] == cloud.ssecurity


async def test_reconfigure_finds_the_vacuum_among_several(
    hass, loaded_entry, cloud, vacuum, other_vacuum
):
    cloud.vacuums.insert(0, other_vacuum)
    # Paired again, a vacuum keeps its address and gets another token.
    cloud.tokens[vacuum.device_id] = "ab" * 16
    result = await loaded_entry.start_reconfigure_flow(hass)
    result = await _answer(hass, result, {"cloud_country": "de"})
    assert result["reason"] == "reconfigure_successful"
    assert loaded_entry.data["token"] == "ab" * 16


async def test_reconfigure_a_vacuum_the_account_lists_without_its_mac(
    hass, loaded_entry, cloud, vacuum
):
    _list_without_mac(vacuum)
    result = await loaded_entry.start_reconfigure_flow(hass)
    result = await _answer(hass, result, {"cloud_country": "de"})
    assert result["reason"] == "reconfigure_successful"


async def test_the_session_a_flow_renewed_outlives_the_flow(
    hass, loaded_entry, cloud, vacuum
):
    """The renewal spends the login of the entry, whatever the flow does next."""
    cloud.expire_service_token()
    vacuum.host = None
    result = await loaded_entry.start_reconfigure_flow(hass)
    result = await _answer(hass, result, {"cloud_country": "de"})
    assert result["reason"] == "no_local_ip"
    assert cloud.sign_ins == 1
    assert loaded_entry.data["cloud_pass_token"] == cloud.pass_token

    # The entry goes on with it, and its client outlives the flow too.
    client = loaded_entry.runtime_data.coordinator.cloud
    await client.async_list_devices()
    assert cloud.sign_ins == 1
    cloud.expire_service_token()
    await client.async_list_devices()
    assert cloud.sign_ins == 2


@pytest.fixture
async def renewal(hass, loaded_entry, vacuum, cloud):
    """A renewal of the session of the entry, whose answer is on its way."""
    cloud.expire_service_token()

    async def begin():
        gate = RequestGate(cloud, "sign_in")
        # Whose text is asked to the account.
        vacuum.raise_fault(68)
        await loaded_entry.runtime_data.coordinator.async_refresh()
        await gate.wait(hass)
        return gate

    return begin


async def test_reconfigure_during_a_renewal_shares_its_session(
    hass, loaded_entry, cloud, renewal
):
    gate = await renewal()
    flow = await loaded_entry.start_reconfigure_flow(hass)
    answer = hass.async_create_task(_answer(hass, flow, {"cloud_country": "de"}))
    await asyncio.sleep(0.05)
    gate.open()
    assert (await answer)["reason"] == "reconfigure_successful"
    assert cloud.sign_ins == 1
    assert not cloud.requests["qr_start"]
    assert loaded_entry.data["cloud_pass_token"] == cloud.pass_token
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)


@pytest.mark.parametrize("is_refused", [False, True], ids=["renewed", "refused"])
async def test_a_sign_in_outlives_the_renewal_of_the_session_it_replaces(
    hass, loaded_entry, cloud, renewal, is_refused
):
    """The unload waits for that renewal, which ends after the new session is stored."""
    if is_refused:
        cloud.pass_token = "replaced"
    gate = await renewal()
    cloud.user_id = "1000000002"
    flow = await loaded_entry.start_reconfigure_flow(hass)
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"cloud_country": "de", "sign_in": True}
    )
    # Waiting for Home Assistant to have nothing to do would wait for the renewal.
    async with asyncio.timeout(5):
        while flow["type"] is FlowResultType.SHOW_PROGRESS:
            await asyncio.sleep(0.01)
            flow = await hass.config_entries.flow.async_configure(flow["flow_id"])
    assert flow["reason"] == "reconfigure_successful"
    await asyncio.sleep(0.05)
    gate.open()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert loaded_entry.state is ConfigEntryState.LOADED
    assert loaded_entry.data["cloud_user_id"] == "1000000002"
    assert loaded_entry.data["cloud_pass_token"] == cloud.pass_token
    assert loaded_entry.data["cloud_service_token"] == cloud.service_token
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert cloud.sign_ins == 1


async def test_the_scan_is_waited_for_as_long_as_the_code_lives(hass, cloud):
    await _add(hass)
    (sign_in,) = cloud.sign_in_sessions
    # The minute the account server told, and what its answer takes to arrive.
    assert sign_in.timeouts["scan"] == 75


async def test_reconfigure_finds_the_vacuum_by_a_token_in_any_case(
    hass, loaded_entry, cloud, vacuum, other_vacuum
):
    hass.config_entries.async_update_entry(
        loaded_entry, data={**loaded_entry.data, "token": "ab" * 16}
    )
    cloud.vacuums.insert(0, other_vacuum)
    cloud.tokens[vacuum.device_id] = "AB" * 16
    mac = _list_without_mac(vacuum)
    result = await loaded_entry.start_reconfigure_flow(hass)
    result = await _answer(hass, result, {"cloud_country": "de"})
    assert result["reason"] == "reconfigure_successful"
    assert loaded_entry.data["host"] == vacuum.host
    assert loaded_entry.unique_id == mac


async def _find(hass, mac: str, address: str):
    return await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_DHCP},
        data=DhcpServiceInfo(
            ip=address, hostname="vacuum", macaddress=mac.replace(":", "").lower()
        ),
    )


async def test_a_vacuum_with_a_new_address_is_followed(hass, loaded_entry, vacuum):
    vacuum.host = "192.0.2.88"
    result = await _find(hass, vacuum.mac, "192.0.2.88")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert loaded_entry.data["host"] == "192.0.2.88"
    assert loaded_entry.state is ConfigEntryState.LOADED
    assert hass.states.get("vacuum.vacuum").state == "docked"


@pytest.mark.parametrize("known_by", ["device info", "unique id"])
async def test_either_mac_tells_whose_entry_it_is(hass, loaded_entry, vacuum, known_by):
    """The unique id is a device id when the account gave no MAC address."""
    if known_by == "device info":
        hass.config_entries.async_update_entry(loaded_entry, unique_id="did-1")
    else:
        info = {**loaded_entry.data["device_info"], "mac_address": None}
        hass.config_entries.async_update_entry(
            loaded_entry, data={**loaded_entry.data, "device_info": info}
        )
    vacuum.host = "192.0.2.88"
    await _find(hass, vacuum.mac, "192.0.2.88")
    assert loaded_entry.data["host"] == "192.0.2.88"
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_an_address_where_the_vacuum_does_not_answer_is_not_followed(
    hass, loaded_entry, vacuum
):
    coordinator = loaded_entry.runtime_data.coordinator
    result = await _find(hass, vacuum.mac, "192.0.2.88")
    assert result["reason"] == "local_unreachable"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert loaded_entry.data["host"] == vacuum.host
    assert loaded_entry.runtime_data.coordinator is coordinator
    assert hass.states.get("vacuum.vacuum").state == "docked"


async def test_a_new_address_is_not_waited_for_for_long(hass, loaded_entry, vacuum):
    """The library gives up after most of a minute."""

    async def never_answer(_self, _method, _params):
        await asyncio.Event().wait()

    host = vacuum.host
    with (
        patch.object(config_flow, "_NEW_ADDRESS_PATIENCE_SECONDS", 0.05),
        patch.object(MiotTransport, "request", never_answer),
    ):
        async with asyncio.timeout(5):
            result = await _find(hass, vacuum.mac, "192.0.2.88")
    assert result["reason"] == "local_unreachable"
    assert loaded_entry.data["host"] == host
    # Less than what the library takes, and enough for it to greet the vacuum twice.
    assert 10 < config_flow._NEW_ADDRESS_PATIENCE_SECONDS < 20


async def test_a_vacuum_at_the_same_address_is_left_alone(
    hass, loaded_entry, vacuum, cloud
):
    coordinator = loaded_entry.runtime_data.coordinator
    vacuum.requests.clear()
    await _find(hass, vacuum.mac, vacuum.host)
    assert not vacuum.requests
    await hass.async_block_till_done(wait_background_tasks=True)
    assert loaded_entry.runtime_data.coordinator is coordinator
    assert not cloud.requests


async def test_another_device_does_not_change_the_address(hass, loaded_entry, vacuum):
    result = await _find(hass, "02:00:00:00:00:99", "192.0.2.88")
    assert result["reason"] == "already_configured"
    assert loaded_entry.data["host"] == vacuum.host


async def test_home_assistant_watches_the_address_of_the_vacuums(hass):
    matchers = await async_get_dhcp(hass)
    assert {"domain": DOMAIN, "registered_devices": True} in matchers

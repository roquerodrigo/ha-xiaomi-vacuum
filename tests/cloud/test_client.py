import asyncio

import aiohttp
import pytest
import requests

from custom_components.xiaomi_vacuum.cloud import (
    XiaomiCloud,
    XiaomiCloudAuthError,
    XiaomiCloudConnectionError,
    XiaomiCloudError,
)
from custom_components.xiaomi_vacuum.models import CloudSessionTokens, XiaomiCloudDevice
from custom_components.xiaomi_vacuum.spec import (
    MODELS,
    XiaomiMapFormat,
    is_miio_action,
)
from tests.vacuum_device import FakeVacuum
from tests.xiaomi_cloud import (
    CLIENT_ID,
    PASS_TOKEN,
    QR_START,
    SERVICE_TOKEN,
    SSECURITY,
    USER_ID,
    FakeXiaomiCloud,
    RequestGate,
    fault_message,
    online,
)

TOKENS = CloudSessionTokens(SSECURITY, SERVICE_TOKEN, USER_ID, PASS_TOKEN, CLIENT_ID)
OLD_TOKENS = CloudSessionTokens(SSECURITY, SERVICE_TOKEN, USER_ID)
FAULT_EVENT = {"siid": 2, "eiid": 3}


@pytest.fixture
def vacuum() -> FakeVacuum:
    return FakeVacuum("xiaomi.vacuum.d109gl")


@pytest.fixture
def server(vacuum) -> FakeXiaomiCloud:
    server = FakeXiaomiCloud(vacuum)
    with online(server):
        yield server


@pytest.fixture
def stored() -> list[CloudSessionTokens]:
    """The sessions the integration was asked to store."""
    return []


@pytest.fixture
def cloud(hass, server, stored) -> XiaomiCloud:
    return XiaomiCloud(
        hass, "de", TOKENS, on_session_refreshed=lambda _old, new: stored.append(new)
    )


@pytest.fixture
def device(cloud, vacuum) -> XiaomiCloudDevice:
    """The vacuum, found on an earlier setup."""
    device = XiaomiCloudDevice(
        vacuum.device_id, vacuum.name, vacuum.model, "0" * 32, "de"
    )
    cloud.adopt_device(device)
    return device


ENDPOINTS = XiaomiMapFormat().url_endpoints


async def test_a_sign_in_by_qr_code(hass, server):
    cloud = XiaomiCloud(hass, "de")
    assert cloud.tokens is None
    image, url, wait_seconds = await cloud.async_qr_start()
    assert (image, url, wait_seconds) == (b"PNG", QR_START["lp"], 60)
    await cloud.async_qr_login(url, wait_seconds)
    assert cloud.tokens == CloudSessionTokens(
        ssecurity=server.ssecurity,
        service_token=server.service_token,
        user_id=USER_ID,
        pass_token=server.pass_token,
        device_id=cloud.tokens.device_id,
    )
    assert cloud.tokens.device_id
    assert await cloud.async_list_devices()
    assert [session.is_detached for session in server.sign_in_sessions] == [True]


@pytest.mark.parametrize(
    "failure",
    [
        TimeoutError(),
        aiohttp.ClientError("reset"),
        503,
        "<html>",
        '{"waiting": true}',
        '{"passToken": "SUPERSECRET", "location": "https://loc.example.com"}',
        '{"ssecurity": "SUPERSECRET", "location": "https://loc.example.com"}',
        '{"ssecurity": "SUPERSECRET", "userId": 42}',
        "[]",
    ],
    ids=str,
)
async def test_a_code_nobody_scanned_leaves_no_session(hass, server, failure, caplog):
    cloud = XiaomiCloud(hass, "de")
    server.failures["scan"] = failure
    with pytest.raises(XiaomiCloudAuthError, match="not scanned"):
        await cloud.async_qr_login(QR_START["lp"], 1)
    assert cloud.tokens is None
    assert "SUPERSECRET" not in caplog.text
    assert [session.is_detached for session in server.sign_in_sessions] == [True]


@pytest.mark.parametrize("failure", [TimeoutError(), 403], ids=str)
async def test_a_sign_in_without_its_token_leaves_no_session(hass, server, failure):
    cloud = XiaomiCloud(hass, "de")
    server.failures["service_token"] = failure
    with pytest.raises(XiaomiCloudAuthError):
        await cloud.async_qr_login(QR_START["lp"], 1)
    assert cloud.tokens is None


async def test_a_cancelled_sign_in_releases_its_session(hass, server):
    server.scanned.clear()
    sign_in = hass.async_create_task(
        XiaomiCloud(hass, "de").async_qr_login(QR_START["lp"], 300)
    )
    await asyncio.sleep(0)
    sign_in.cancel()
    await asyncio.gather(sign_in, return_exceptions=True)
    assert [session.is_detached for session in server.sign_in_sessions] == [True]


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (500, XiaomiCloudConnectionError),
        ("<html>", XiaomiCloudConnectionError),
        ("[]", XiaomiCloudError),
        ('{"qr": "https://account.xiaomi.com/qr.png"}', XiaomiCloudError),
    ],
)
async def test_a_sign_in_that_does_not_start(hass, server, answer, error):
    server.failures["qr_start"] = answer
    with pytest.raises(error):
        await XiaomiCloud(hass, "de").async_qr_start()


async def test_the_vacuum_is_found_by_its_token(cloud, vacuum, server):
    server.vacuums.insert(0, FakeVacuum("xiaomi.vacuum.b108gl"))
    server.tokens[vacuum.device_id] = "ab" * 16
    found = await cloud.async_resolve_device("AB" * 16)
    assert cloud.device is found
    assert found == XiaomiCloudDevice(
        device_id=vacuum.device_id,
        name=vacuum.name,
        model=vacuum.model,
        token="ab" * 16,
        country="de",
        local_ip=vacuum.host,
        mac=vacuum.mac,
    )


async def test_each_region_has_its_own_server(hass, server):
    server.region = "cn"
    devices = await XiaomiCloud(hass, "cn", TOKENS).async_list_devices()
    assert [device.country for device in devices] == ["cn"]
    assert await XiaomiCloud(hass, "de", TOKENS).async_list_devices() == []


async def test_nothing_is_requested_without_the_vacuum_of_the_account(cloud, server):
    assert await cloud.async_get_map_bytes("0/abc", ENDPOINTS) is None
    assert await cloud.async_call_action(2, 1) is None
    assert await cloud.async_fault_text(7) is None
    with pytest.raises(XiaomiCloudConnectionError):
        await cloud.async_fault_history(FAULT_EVENT)
    assert not server.requests


@pytest.mark.parametrize("endpoint", ["map_url", "map_url_pro"])
async def test_the_map_comes_from_the_endpoint_that_has_it(
    cloud, device, server, endpoint
):
    server.map_blob = b"blob"
    server.map_endpoint = endpoint
    assert await cloud.async_get_map_bytes("0/abc", ENDPOINTS) == b"blob"


async def test_the_endpoint_that_had_the_map_goes_first(cloud, device, server):
    server.map_blob = b"blob"
    server.map_endpoint = "map_url_pro"
    for _ in range(4):
        assert await cloud.async_get_map_bytes("0/abc", ENDPOINTS) == b"blob"
    assert (server.requests["map_url"], server.requests["map_url_pro"]) == (1, 4)
    server.map_endpoint = "map_url"
    assert await cloud.async_get_map_bytes("0/abc", ENDPOINTS) == b"blob"


async def test_a_map_the_account_does_not_have_is_none(cloud, device, server):
    assert await cloud.async_get_map_bytes("0/abc", ENDPOINTS) is None
    server.map_blob = b"blob"
    server.failures["map_download"] = 404
    assert await cloud.async_get_map_bytes("0/abc", ENDPOINTS) is None


@pytest.mark.parametrize("model", sorted(MODELS))
async def test_every_action_of_a_model_reaches_the_account(
    cloud, device, server, model
):
    actions = MODELS[model].actions
    addresses = [
        action
        for name in actions.__slots__
        if (action := getattr(actions, name)) and not is_miio_action(action)
    ]
    for address in addresses:
        answer = await cloud.async_call_action(
            address["siid"], address["aiid"], ["payload"]
        )
        assert answer["code"] == 0
    assert server.actions == [
        {
            "did": device.device_id,
            "siid": address["siid"],
            "aiid": address["aiid"],
            "in": ["payload"],
        }
        for address in addresses
    ]


async def test_an_action_without_input_sends_an_empty_list(cloud, device, server):
    await cloud.async_call_action(2, 1)
    assert server.actions[0]["in"] == []


async def test_the_fault_history_has_only_the_faults_of_the_model(
    cloud, device, server
):
    cleaned = fault_message(1, "Cleaning completed")
    cleaned["params"]["body"]["event"] = "2.2"
    server.messages = [fault_message(100025, "Refill the water tank"), cleaned]
    assert await cloud.async_fault_history(FAULT_EVENT) == [
        {
            "code": 100025,
            "text": "Refill the water tank",
            "timestamp": 1794441000,
        }
    ]
    server.messages *= 60
    assert len(await cloud.async_fault_history(FAULT_EVENT, limit=100)) == 50


async def test_a_history_that_could_not_be_read_is_not_empty(cloud, device, server):
    server.failures["messages"] = 502
    with pytest.raises(XiaomiCloudConnectionError, match="HTTP 502"):
        await cloud.async_fault_history(FAULT_EVENT)


async def test_the_text_of_a_fault_is_asked_once(cloud, device, server):
    server.messages = [fault_message(7, "Newest"), fault_message(7, "Oldest")]
    assert await cloud.async_fault_text(7) == "Newest"
    assert await cloud.async_fault_text(7) == "Newest"
    assert await cloud.async_fault_text(0) is None
    assert server.requests["messages"] == 1


async def test_the_text_of_a_fault_may_come_after_the_fault(
    cloud, device, server, freezer
):
    assert await cloud.async_fault_text(7) is None
    server.messages = [fault_message(7, "Refill the water tank")]
    freezer.tick(59)
    assert await cloud.async_fault_text(7) is None
    assert server.requests["messages"] == 1
    freezer.tick(2)
    assert await cloud.async_fault_text(7) == "Refill the water tank"
    assert cloud.known_fault_text(7) == "Refill the water tank"


async def test_a_fault_without_a_text_is_asked_three_times_at_most(
    cloud, device, server, freezer
):
    """Some codes never have one, such as 100028 on the 5 Pro."""
    for _ in range(500):
        assert await cloud.async_fault_text(100028) is None
        freezer.tick(10)
    assert server.requests["messages"] == 3


@pytest.mark.parametrize("failure", [502, "<html>", requests.Timeout("slow")], ids=str)
async def test_a_feed_that_could_not_be_read_proves_nothing(
    cloud, device, server, freezer, failure
):
    server.messages = [fault_message(7, "Refill the water tank")]
    server.failures["messages"] = failure
    for _ in range(8):
        assert await cloud.async_fault_text(7) is None
        freezer.tick(3601)
    assert server.requests["messages"] == 8
    server.failures.clear()
    assert await cloud.async_fault_text(7) == "Refill the water tank"


async def test_a_feed_that_cannot_be_read_is_left_alone_for_longer_each_time(
    cloud, device, server, freezer
):
    server.failures["messages"] = 502
    for _ in range(360):
        await cloud.async_fault_text(7)
        freezer.tick(10)
    # In an hour: at 0, 1 and 11 minutes.
    assert server.requests["messages"] == 3


async def test_a_lost_session_is_not_asked_for_texts_at_every_poll(
    hass, vacuum, server, freezer
):
    server.expire_service_token()
    cloud = XiaomiCloud(hass, "de", OLD_TOKENS)
    cloud.adopt_device(
        XiaomiCloudDevice(vacuum.device_id, "Vacuum", vacuum.model, "0" * 32, "de")
    )
    with pytest.raises(XiaomiCloudAuthError):
        await cloud.async_fault_text(7)
    freezer.tick(30)
    assert await cloud.async_fault_text(7) is None
    assert server.requests["messages"] == 1


@pytest.mark.parametrize("status", [401, 403, 426])
async def test_a_refused_session_is_an_auth_error(hass, server, status):
    cloud = XiaomiCloud(hass, "de", OLD_TOKENS)
    server.failures["homes"] = status
    with pytest.raises(XiaomiCloudAuthError, match=f"HTTP {status}"):
        await cloud.async_list_devices()


async def test_the_reason_of_a_refusal_is_told(hass, server):
    server.expire_service_token()
    with pytest.raises(XiaomiCloudAuthError, match="SERVICETOKEN_EXPIRED"):
        await XiaomiCloud(hass, "de", OLD_TOKENS).async_list_devices()


@pytest.mark.parametrize(
    "failure",
    [
        requests.ConnectionError("no route"),
        requests.Timeout("slow"),
        500,
        "<html>",
        {"code": 3, "message": "busy"},
        {"code": 0},
        {"code": 0, "result": {"device_info": [{"name": "no id"}]}},
        ["not an object"],
    ],
    ids=str,
)
async def test_a_cloud_that_does_not_answer_is_a_connection_error(
    cloud, server, failure
):
    server.failures["devices"] = failure
    with pytest.raises(XiaomiCloudConnectionError):
        await cloud.async_list_devices()


async def test_a_connection_error_does_not_tell_the_secrets(cloud, server):
    url = f"/app/v2/homeroom/gethome?ssecurity={SSECURITY}&_nonce=abc"
    server.failures["homes"] = requests.ConnectionError(
        f"Max retries exceeded with url: {url} (Caused by timeout)"
    )
    with pytest.raises(XiaomiCloudConnectionError) as raised:
        await cloud.async_list_devices()
    assert SSECURITY not in str(raised.value)
    assert "Caused by timeout" in str(raised.value)


async def test_a_request_without_a_session_is_refused(hass, server):
    with pytest.raises(XiaomiCloudError, match="nobody has signed in"):
        await XiaomiCloud(hass, "de").async_list_devices()


async def test_an_expired_session_is_renewed_once_and_stored(cloud, server, stored):
    server.expire_service_token()
    results = await asyncio.gather(*(cloud.async_list_devices() for _ in range(4)))
    assert all(len(devices) == 1 for devices in results)
    assert server.sign_ins == 1
    assert stored == [
        CloudSessionTokens(
            ssecurity=server.ssecurity,
            service_token=server.service_token,
            user_id=USER_ID,
            pass_token=server.pass_token,
            device_id=CLIENT_ID,
        )
    ]
    assert cloud.tokens == stored[0]


async def test_a_renewal_keeps_the_pass_token_that_did_not_rotate(
    cloud, server, stored, monkeypatch
):
    server.expire_service_token()
    new_session = server.new_session

    def without_a_pass_token():
        return {**new_session(), "passToken": None}

    monkeypatch.setattr(server, "new_session", without_a_pass_token)
    await cloud.async_list_devices()
    assert stored[0].pass_token == PASS_TOKEN


async def test_a_refused_renewal_is_not_asked_again(cloud, server, stored):
    server.expire_service_token()
    server.pass_token = "replaced"
    for _ in range(3):
        with pytest.raises(XiaomiCloudAuthError):
            await cloud.async_list_devices()
    assert server.sign_ins == 1
    assert not stored
    assert cloud.tokens == TOKENS


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ('{"code": 70016}', XiaomiCloudAuthError),
        ('{"code": 0, "notificationUrl": "https://x"}', XiaomiCloudAuthError),
        ('{"code": 10031}', XiaomiCloudConnectionError),
        ("{}", XiaomiCloudConnectionError),
        ("[]", XiaomiCloudConnectionError),
        ("<html>", XiaomiCloudConnectionError),
        (503, XiaomiCloudConnectionError),
        (429, XiaomiCloudConnectionError),
        (requests.Timeout("slow"), XiaomiCloudConnectionError),
    ],
    ids=str,
)
async def test_only_a_login_challenge_is_a_refusal(cloud, server, answer, error):
    server.expire_service_token()
    server.failures["sign_in"] = answer
    with pytest.raises(XiaomiCloudError) as raised:
        await cloud.async_list_devices()
    assert type(raised.value) is error


@pytest.mark.parametrize("failure", [502, requests.Timeout("slow")], ids=str)
async def test_the_pass_token_of_half_a_renewal_is_stored(
    cloud, server, stored, failure
):
    """The old one was spent, so losing the new one would cost a QR code."""
    server.expire_service_token()
    server.failures["service_token"] = failure
    with pytest.raises(XiaomiCloudConnectionError):
        await cloud.async_list_devices()
    assert [tokens.pass_token for tokens in stored] == [server.pass_token]
    assert stored[0].service_token == SERVICE_TOKEN
    assert stored[0].ssecurity == SSECURITY


async def test_a_renewal_waits_after_a_failure_and_then_works(cloud, server, freezer):
    server.expire_service_token()
    server.failures["sign_in"] = 503
    with pytest.raises(XiaomiCloudConnectionError):
        await cloud.async_list_devices()
    server.failures.clear()
    freezer.tick(299)
    with pytest.raises(XiaomiCloudConnectionError, match="not renewed now"):
        await cloud.async_list_devices()
    assert server.sign_ins == 1
    freezer.tick(2)
    assert await cloud.async_list_devices()
    assert server.sign_ins == 2


async def test_a_renewal_that_works_starts_the_pauses_again(cloud, server, freezer):
    server.failures["sign_in"] = 503
    server.expire_service_token()
    for _ in range(4):
        with pytest.raises(XiaomiCloudConnectionError):
            await cloud.async_list_devices()
        freezer.tick(6 * 3600)
    server.failures.clear()
    assert await cloud.async_list_devices()

    server.expire_service_token()
    server.failures["sign_in"] = 503
    with pytest.raises(XiaomiCloudConnectionError):
        await cloud.async_list_devices()
    server.failures.clear()
    freezer.tick(301)
    assert await cloud.async_list_devices()


async def test_a_renewal_is_tried_every_six_hours_in_the_end(cloud, server, freezer):
    server.expire_service_token()
    server.failures["sign_in"] = 503
    for pause in (5, 10, 20, 40, 80, 160, 320, 360, 360, 360):
        sign_ins = server.sign_ins
        for wait in (0, pause * 60 - 1):
            freezer.tick(wait)
            with pytest.raises(XiaomiCloudConnectionError):
                await cloud.async_list_devices()
            assert server.sign_ins == sign_ins + 1, pause
        freezer.tick(2)


async def test_no_request_waits_for_an_answer_for_long(cloud, device, server):
    """A thread of the executor is held meanwhile."""
    server.map_blob = b"blob"
    await cloud.async_qr_start()
    server.expire_service_token()
    await cloud.async_list_devices()
    await cloud.async_get_map_bytes("0/abc", ENDPOINTS)
    await cloud.async_call_action(2, 1)
    await cloud.async_fault_text(7)
    assert not {
        *("qr_start", "qr_image", "sign_in", "service_token", "homes", "devices"),
        *("map_url", "map_url_pro", "map_download", "action", "messages"),
    } - set(server.requests)
    assert server.timeouts == {10}


async def test_a_closed_client_asks_nobody_to_sign_in(hass, cloud, server):
    """Who closed it may have a newer session already."""
    server.expire_service_token()
    server.pass_token = "replaced"
    gate = RequestGate(server, "sign_in")
    call = hass.async_create_task(cloud.async_list_devices())
    await gate.wait(hass)
    closing = hass.async_create_task(cloud.async_close())
    await asyncio.sleep(0)
    gate.open()
    with pytest.raises(XiaomiCloudConnectionError):
        await call
    await closing


async def test_a_new_session_that_is_refused_is_not_renewed_in_a_loop(
    cloud, server, freezer
):
    server.failures["homes"] = 426
    for _ in range(6 * 24):
        with pytest.raises(XiaomiCloudConnectionError):
            await cloud.async_list_devices()
        freezer.tick(600)
    # In a day: the pause doubles from five minutes to six hours.
    assert server.sign_ins <= 11


async def test_a_renewal_whose_caller_was_cancelled_is_stored(
    hass, cloud, server, stored
):
    """The login was spent, so losing the new one would cost a QR code."""
    server.expire_service_token()
    gate = RequestGate(server, "sign_in")
    call = hass.async_create_task(cloud.async_list_devices())
    await gate.wait(hass)
    call.cancel()
    await asyncio.gather(call, return_exceptions=True)
    assert call.cancelled()

    closing = hass.async_create_task(cloud.async_close())
    await asyncio.sleep(0.05)
    assert not closing.done()
    gate.open()
    await closing
    assert [tokens.pass_token for tokens in stored] == [server.pass_token]
    assert server.sign_ins == 1


async def test_a_closed_client_does_not_sign_in(cloud, server):
    server.expire_service_token()
    await cloud.async_close()
    with pytest.raises(XiaomiCloudConnectionError):
        await cloud.async_list_devices()
    assert server.sign_ins == 0


async def test_a_session_without_a_pass_token_is_not_renewed(hass, server, stored):
    server.expire_service_token()
    cloud = XiaomiCloud(
        hass,
        "de",
        OLD_TOKENS,
        on_session_refreshed=lambda _old, new: stored.append(new),
    )
    with pytest.raises(XiaomiCloudAuthError):
        await cloud.async_list_devices()
    assert server.sign_ins == 0
    assert not stored

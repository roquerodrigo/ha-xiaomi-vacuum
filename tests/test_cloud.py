from __future__ import annotations

import contextlib
import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import requests

from custom_components.xiaomi_vacuum.cloud import (
    XiaomiCloud,
    XiaomiCloudConnectionError,
    XiaomiCloudError,
    XiaomiDeviceInfo,
    _XiaomiCloudConnector,
)
from custom_components.xiaomi_vacuum.cloud.redaction import response_key_names
from custom_components.xiaomi_vacuum.spec import D109GL


def _resp(status=200, text="", cookies=None, content=b""):
    r = MagicMock()
    r.status_code = status
    r.text = text
    r.content = content
    r.cookies = cookies or {}
    return r


def _connector_with_session(session_mock):
    c = _XiaomiCloudConnector()
    c._session = session_mock
    return c


def _aio_resp(status=200, text="", token_cookie=None):
    """Mock an aiohttp ClientResponse usable as `async with session.get(...) as r`."""
    r = MagicMock()
    r.status = status
    r.text = AsyncMock(return_value=text)
    if token_cookie is None:
        r.cookies.get = MagicMock(return_value=None)
    else:
        cookie = MagicMock()
        cookie.value = token_cookie
        r.cookies.get = MagicMock(return_value=cookie)
    r.__aenter__ = AsyncMock(return_value=r)
    r.__aexit__ = AsyncMock(return_value=None)
    return r


def _patch_aiohttp(*responses):
    """Patch async_create_clientsession to a session whose .get yields `responses`."""
    session = MagicMock()
    session.get = MagicMock(side_effect=list(responses))
    return patch(
        "custom_components.xiaomi_vacuum.cloud.client.async_create_clientsession",
        return_value=session,
    )


def test_api_url_cn_no_prefix():
    assert _XiaomiCloudConnector._api_url("cn") == "https://api.io.mi.com/app"


def test_api_url_other_country():
    assert _XiaomiCloudConnector._api_url("de") == "https://de.api.io.mi.com/app"


def test_to_json_strips_marker():
    raw = '&&&START&&&{"a":1}'
    assert _XiaomiCloudConnector._to_json(raw) == {"a": 1}


def test_rc4_roundtrip():
    import base64

    pwd = base64.b64encode(b"\x00" * 32).decode()
    enc = _XiaomiCloudConnector._encrypt_rc4(pwd, "hello")
    dec = _XiaomiCloudConnector._decrypt_rc4(pwd, enc)
    assert dec.decode() == "hello"


def test_signed_nonce_deterministic():
    import base64

    c = _XiaomiCloudConnector()
    c._ssecurity = base64.b64encode(b"\x01" * 32).decode()
    nonce = base64.b64encode(b"\x02" * 12).decode()
    assert c._signed_nonce(nonce) == c._signed_nonce(nonce)


def test_start_qr_login_returns_image_lp_url_and_timeout():
    sess = MagicMock()
    sess.get.side_effect = [
        _resp(text='&&&START&&&{"qr":"https://q","lp":"https://lp","timeout":120}'),
        _resp(content=b"PNG_BYTES"),
    ]
    c = _connector_with_session(sess)
    qr, lp, timeout = c.start_qr_login()
    assert qr == b"PNG_BYTES"
    assert lp == "https://lp"
    assert timeout == 120


def test_poll_qr_login_success_returns_true_and_sets_tokens():
    sess = MagicMock()
    body = '&&&START&&&{"ssecurity":"S","userId":42,"location":"https://loc"}'
    cookies = MagicMock()
    cookies.get = MagicMock(return_value="TOK")
    sess.get.side_effect = [
        _resp(text=body),  # long-polling response
        _resp(cookies=cookies),  # /location → serviceToken cookie
    ]
    c = _connector_with_session(sess)
    assert c.poll_qr_login("https://lp", timeout=10) is True
    assert c._ssecurity == "S"
    assert c._user_id == "42"
    assert c._service_token == "TOK"


def test_poll_qr_login_returns_false_when_service_token_missing():
    sess = MagicMock()
    body = '&&&START&&&{"ssecurity":"S","userId":42,"location":"https://loc"}'
    cookies = MagicMock()
    cookies.get = MagicMock(return_value=None)
    sess.get.side_effect = [
        _resp(text=body),
        _resp(cookies=cookies),
    ]
    c = _connector_with_session(sess)
    assert c.poll_qr_login("https://lp", timeout=10) is False


def test_poll_qr_login_returns_false_on_timeout(monkeypatch):
    sess = MagicMock()
    sess.get.return_value = _resp(text='&&&START&&&{"waiting":true}')
    c = _connector_with_session(sess)
    # 0s timeout → never enters loop → returns False
    assert c.poll_qr_login("https://lp", timeout=0) is False


def test_find_device_returns_match():
    c = _XiaomiCloudConnector()
    target = XiaomiDeviceInfo(
        device_id="d",
        name="x",
        model="m",
        token="abc",
        country="cn",
    )
    with patch.object(c, "iter_devices", return_value=iter([target])):
        result = c.find_device("ABC", "cn")
    assert result is target


def test_find_device_returns_none_when_no_match():
    c = _XiaomiCloudConnector()
    with patch.object(c, "iter_devices", return_value=iter([])):
        assert c.find_device("nope", "cn") is None


def test_get_device_fault_texts_maps_code_to_title():
    c = _XiaomiCloudConnector()
    response = {
        "result": {
            "messages": [
                {
                    "title": "Não foi possível voltar à base para carregar.",
                    "params": {"body": {"event": "2.3", "value": [210009]}},
                },
                # status notice without a code -> ignored
                {
                    "title": "Limpeza concluída",
                    "params": {"body": {"event": "2.2", "value": []}},
                },
            ]
        }
    }
    with patch.object(c, "_encrypted_call", return_value=response):
        texts = c.get_device_fault_texts("us", "1154085352")
    assert texts == {210009: "Não foi possível voltar à base para carregar."}


def test_get_device_fault_texts_empty_on_no_result():
    c = _XiaomiCloudConnector()
    with patch.object(c, "_encrypted_call", return_value=None):
        assert c.get_device_fault_texts("us", "did") == {}


_ENDPOINTS = ("/v2/home/get_interim_file_url", "/v2/home/get_interim_file_url_pro")


def test_get_map_url_pro_endpoint_succeeds_when_first_fails():
    c = _XiaomiCloudConnector()
    responses = [
        {"code": -6, "result": None},
        {"code": 0, "result": {"url": "https://x"}},
    ]
    with patch.object(c, "_encrypted_call", side_effect=responses):
        assert c.get_map_url("us", "obj", _ENDPOINTS) == "https://x"


def test_get_map_url_returns_none_when_both_endpoints_fail():
    c = _XiaomiCloudConnector()
    with patch.object(c, "_encrypted_call", return_value={"code": -6, "result": None}):
        assert c.get_map_url("us", "obj", _ENDPOINTS) is None


def test_get_map_bytes_success():
    sess = MagicMock()
    sess.get.return_value = _resp(content=b"BIN")
    c = _connector_with_session(sess)
    assert c.get_map_bytes("https://x") == b"BIN"


def test_get_map_bytes_non_200_returns_none():
    sess = MagicMock()
    sess.get.return_value = _resp(status=404)
    c = _connector_with_session(sess)
    assert c.get_map_bytes("https://x") is None


async def test_xiaomi_cloud_from_session_skips_login(hass):
    cloud = XiaomiCloud.from_session(hass, "us", "ssec", "tok", "uid")
    assert cloud._logged_in is True
    assert cloud._connector._ssecurity == "ssec"
    assert cloud._connector._service_token == "tok"
    assert cloud._connector._user_id == "uid"


async def test_session_tokens_returns_current_state(hass):
    cloud = XiaomiCloud.from_session(hass, "us", "ssec", "tok", "uid")
    assert cloud.session_tokens() == {
        "ssecurity": "ssec",
        "service_token": "tok",
        "user_id": "uid",
        "pass_token": None,
        "device_id": cloud._connector.device_id,
    }


async def test_async_qr_start(hass):
    cloud = XiaomiCloud(hass, "us")
    with patch.object(
        cloud._connector,
        "start_qr_login",
        return_value=(b"PNG", "https://lp", 60),
    ):
        qr, lp, timeout = await cloud.async_qr_start()
    assert qr == b"PNG"
    assert lp == "https://lp"
    assert timeout == 60


async def test_async_poll_qr_login_success(hass):
    cloud = XiaomiCloud(hass, "us")
    body = (
        '&&&START&&&{"ssecurity":"S","userId":42,"location":"https://loc",'
        '"passToken":"PASS"}'
    )
    with _patch_aiohttp(_aio_resp(text=body), _aio_resp(token_cookie="TOK")):
        assert await cloud._async_poll_qr_login("https://lp", 1) is True
    assert cloud._connector.pass_token == "PASS"
    assert cloud._connector._ssecurity == "S"
    assert cloud._connector._user_id == "42"
    assert cloud._connector._service_token == "TOK"


@pytest.mark.parametrize(
    "get_side_effect", [TimeoutError(), RuntimeError("boom")], ids=["timeout", "crash"]
)
async def test_async_poll_qr_login_detaches_the_session(hass, get_side_effect):
    cloud = XiaomiCloud(hass, "us")
    session = MagicMock()
    session.get = MagicMock(side_effect=get_side_effect)
    session.close = AsyncMock()
    with (
        patch(
            "custom_components.xiaomi_vacuum.cloud.client.async_create_clientsession",
            return_value=session,
        ) as create_session,
        contextlib.suppress(RuntimeError),
    ):
        await cloud._async_poll_qr_login("https://lp", 1)
    create_session.assert_called_once_with(hass, auto_cleanup=False)
    session.detach.assert_called_once_with()
    session.close.assert_not_awaited()


async def test_async_poll_qr_login_returns_false_on_non_200(hass):
    cloud = XiaomiCloud(hass, "us")
    with _patch_aiohttp(_aio_resp(status=503)):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False


async def test_async_poll_qr_login_returns_false_when_body_missing_ssecurity(hass):
    cloud = XiaomiCloud(hass, "us")
    with _patch_aiohttp(_aio_resp(text='&&&START&&&{"waiting":true}')):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False


async def test_async_poll_qr_login_logs_key_names_when_ssecurity_missing(hass, caplog):
    """A body without ssecurity may still carry a pass token — log key names only."""
    cloud = XiaomiCloud(hass, "us")
    body = '&&&START&&&{"passToken":"SUPERSECRET","location":"https://loc"}'
    with _patch_aiohttp(_aio_resp(text=body)), caplog.at_level(logging.DEBUG):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False
    assert "SUPERSECRET" not in caplog.text
    assert "keys: location, passToken" in caplog.text


async def test_async_poll_qr_login_logs_key_names_when_user_id_missing(hass, caplog):
    """The ssecurity session secret must never reach the log, not even on error."""
    cloud = XiaomiCloud(hass, "us")
    body = '&&&START&&&{"ssecurity":"SUPERSECRET","location":"https://loc"}'
    with _patch_aiohttp(_aio_resp(text=body)), caplog.at_level(logging.DEBUG):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False
    assert "SUPERSECRET" not in caplog.text
    assert "keys: location, ssecurity" in caplog.text


async def test_async_poll_qr_login_returns_false_when_service_token_missing(hass):
    cloud = XiaomiCloud(hass, "us")
    body = '&&&START&&&{"ssecurity":"S","userId":42,"location":"https://loc"}'
    with _patch_aiohttp(_aio_resp(text=body), _aio_resp(token_cookie=None)):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False


async def test_async_poll_qr_login_returns_false_on_timeout(hass):

    cloud = XiaomiCloud(hass, "us")
    session = MagicMock()
    session.get = MagicMock(side_effect=TimeoutError())
    with patch(
        "custom_components.xiaomi_vacuum.cloud.client.async_create_clientsession",
        return_value=session,
    ):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False


async def test_async_qr_login_success_sets_logged_in(hass):
    cloud = XiaomiCloud(hass, "us")
    with patch.object(cloud, "_async_poll_qr_login", AsyncMock(return_value=True)):
        await cloud.async_qr_login("https://lp", wait_seconds=1)
    assert cloud._logged_in is True


async def test_async_qr_login_raises_auth_error_on_failure(hass):
    from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError

    cloud = XiaomiCloud(hass, "us")
    with (
        patch.object(cloud, "_async_poll_qr_login", AsyncMock(return_value=False)),
        pytest.raises(XiaomiCloudAuthError, match="not scanned"),
    ):
        await cloud.async_qr_login("https://lp", wait_seconds=1)
    assert cloud._logged_in is False


async def test_async_poll_qr_login_returns_false_when_location_missing(hass):
    cloud = XiaomiCloud(hass, "us")
    body = '&&&START&&&{"ssecurity":"S","userId":42}'
    with _patch_aiohttp(_aio_resp(text=body)):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False
    # An incomplete login must not leave partial tokens on the connector.
    assert cloud._connector.ssecurity is None


async def test_async_poll_qr_login_returns_false_when_token_fetch_non_200(hass):
    cloud = XiaomiCloud(hass, "us")
    body = '&&&START&&&{"ssecurity":"S","userId":42,"location":"https://loc"}'
    with _patch_aiohttp(_aio_resp(text=body), _aio_resp(status=403)):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False


async def test_async_poll_qr_login_returns_false_on_token_fetch_timeout(hass):
    cloud = XiaomiCloud(hass, "us")
    body = '&&&START&&&{"ssecurity":"S","userId":42,"location":"https://loc"}'
    session = MagicMock()
    session.get = MagicMock(side_effect=[_aio_resp(text=body), TimeoutError()])
    with patch(
        "custom_components.xiaomi_vacuum.cloud.client.async_create_clientsession",
        return_value=session,
    ):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False


async def test_async_resolve_device_not_found_raises(hass):
    cloud = XiaomiCloud(hass, "us")
    with (
        patch.object(cloud._connector, "find_device", return_value=None),
        pytest.raises(XiaomiCloudError, match="No device matching") as raised,
    ):
        await cloud.async_resolve_device("abc")
    assert "abc" not in str(raised.value)


async def test_connection_error_text_redacts_url_query_string(hass):
    """The signed query string (which carries ssecurity) must never be logged."""
    cloud = XiaomiCloud(hass, "us")
    upstream = requests.ConnectionError(
        "Max retries exceeded with url: /app/v2/homeroom/gethome"
        "?data=x&ssecurity=SUPERSECRET&_nonce=y (connection refused)"
    )
    with (
        patch.object(cloud._connector, "find_device", side_effect=upstream),
        pytest.raises(XiaomiCloudConnectionError) as raised,
    ):
        await cloud.async_resolve_device("abc")
    assert "SUPERSECRET" not in str(raised.value)
    assert "?<redacted>" in str(raised.value)


async def test_async_resolve_device_maps_network_failure(hass):
    cloud = XiaomiCloud(hass, "us")
    with (
        patch.object(
            cloud._connector,
            "find_device",
            side_effect=requests.ConnectionError("dns failure"),
        ),
        pytest.raises(XiaomiCloudConnectionError, match="Cannot reach"),
    ):
        await cloud.async_resolve_device("abc")


async def test_run_maps_malformed_response_to_connection_error(hass):
    """A 200 body that fails base64/JSON decoding surfaces as a typed error."""
    cloud = XiaomiCloud(hass, "us")
    with (
        patch.object(
            cloud._connector,
            "find_device",
            side_effect=json.JSONDecodeError("Expecting value", "<html>", 0),
        ),
        pytest.raises(XiaomiCloudConnectionError, match="Malformed response"),
    ):
        await cloud.async_resolve_device("abc")


def test_start_qr_login_raises_on_http_error():
    from custom_components.xiaomi_vacuum.cloud.errors import (
        XiaomiCloudConnectionError as ConnectionErr,
    )

    sess = MagicMock()
    sess.get.return_value = _resp(status=503, text="busy")
    c = _connector_with_session(sess)
    with pytest.raises(ConnectionErr, match="HTTP 503"):
        c.start_qr_login()


def test_start_qr_login_raises_on_unexpected_payload():
    sess = MagicMock()
    sess.get.return_value = _resp(status=200, text='{"unexpected": true}')
    c = _connector_with_session(sess)
    with pytest.raises(XiaomiCloudError, match="unexpected payload"):
        c.start_qr_login()


async def test_async_poll_qr_login_returns_false_on_non_json_body(hass):
    cloud = XiaomiCloud(hass, "us")
    with _patch_aiohttp(_aio_resp(text="<html>maintenance</html>")):
        assert await cloud._async_poll_qr_login("https://lp", 1) is False


async def test_async_call_action_maps_network_failure(hass):
    cloud = XiaomiCloud(hass, "us")
    cloud._logged_in = True
    cloud._device = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    with (
        patch.object(
            cloud._connector,
            "call_action",
            side_effect=requests.ConnectionError("dns failure"),
        ),
        pytest.raises(XiaomiCloudConnectionError, match="Cannot reach"),
    ):
        await cloud.async_call_action(2, 10, [])


async def test_async_get_map_bytes_returns_none_when_not_logged_in(hass):
    cloud = XiaomiCloud(hass, "us")
    assert await cloud.async_get_map_bytes("obj", _ENDPOINTS) is None


async def test_async_get_map_bytes_success(hass):
    cloud = XiaomiCloud(hass, "us")
    cloud._logged_in = True
    cloud._device = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    with (
        patch.object(cloud._connector, "get_map_url", return_value="https://x"),
        patch.object(cloud._connector, "get_map_bytes", return_value=b"PNG"),
    ):
        assert await cloud.async_get_map_bytes("obj", _ENDPOINTS) == b"PNG"


async def test_async_get_map_bytes_no_url_returns_none(hass):
    cloud = XiaomiCloud(hass, "us")
    cloud._logged_in = True
    cloud._device = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    with patch.object(cloud._connector, "get_map_url", return_value=None):
        assert await cloud.async_get_map_bytes("obj", _ENDPOINTS) is None


def _signed_connector():
    """A connector with a deterministic ssecurity so signing works."""
    import base64

    c = _XiaomiCloudConnector()
    c._ssecurity = base64.b64encode(b"\x07" * 32).decode()
    c._user_id = "42"
    c._service_token = "TOK"
    return c


def test_poll_qr_login_returns_false_on_request_exception():
    import requests

    sess = MagicMock()
    sess.get.side_effect = requests.RequestException("boom")
    c = _connector_with_session(sess)
    assert c.poll_qr_login("https://lp", timeout=10) is False


def test_poll_qr_login_returns_false_on_non_200():
    sess = MagicMock()
    sess.get.return_value = _resp(status=503, text="busy")
    c = _connector_with_session(sess)
    assert c.poll_qr_login("https://lp", timeout=10) is False


def test_poll_qr_login_returns_false_when_no_ssecurity():
    sess = MagicMock()
    sess.get.return_value = _resp(text='&&&START&&&{"waiting":true}')
    c = _connector_with_session(sess)
    assert c.poll_qr_login("https://lp", timeout=10) is False


def test_poll_qr_login_returns_false_when_location_missing():
    sess = MagicMock()
    body = '&&&START&&&{"ssecurity":"S","userId":42}'
    sess.get.return_value = _resp(text=body)
    c = _connector_with_session(sess)
    assert c.poll_qr_login("https://lp", timeout=10) is False
    assert c._ssecurity == "S"
    assert c._user_id == "42"


def test_fetch_service_token_non_200_returns_false():
    sess = MagicMock()
    sess.get.return_value = _resp(status=403)
    c = _connector_with_session(sess)
    assert c._fetch_service_token("https://loc") is False


def test_iter_homes_yields_owned_and_shared():
    c = _XiaomiCloudConnector()
    response = {
        "result": {
            "homelist": [{"id": 1, "uid": 10}],
            "share_home_list": [{"id": 2, "uid": 20}],
        }
    }
    with patch.object(c, "_encrypted_call", return_value=response):
        homes = list(c._iter_homes("us"))
    assert [h["id"] for h in homes] == [1, 2]


def test_iter_homes_empty_when_no_result():
    c = _XiaomiCloudConnector()
    with patch.object(c, "_encrypted_call", return_value=None):
        assert list(c._iter_homes("us")) == []


def test_iter_home_devices_builds_device_info():
    c = _XiaomiCloudConnector()
    response = {
        "result": {
            "device_info": [
                {
                    "did": "d1",
                    "name": "Vacuum",
                    "model": "xiaomi.vacuum.d109gl",
                    "token": "abc",
                    "localip": "192.168.1.7",
                    "mac": "AA:BB:CC:DD:EE:FF",
                }
            ]
        }
    }
    with patch.object(c, "_encrypted_call", return_value=response):
        devices = list(c._iter_home_devices("us", 1, 10))
    assert len(devices) == 1
    assert devices[0].device_id == "d1"
    assert devices[0].local_ip == "192.168.1.7"
    assert devices[0].mac == "AA:BB:CC:DD:EE:FF"


def test_iter_home_devices_falls_back_to_local_ip_key():
    c = _XiaomiCloudConnector()
    response = {
        "result": {
            "device_info": [
                {
                    "did": "d2",
                    "name": "V",
                    "model": "m",
                    "token": "t",
                    "local_ip": "10.0.0.9",
                }
            ]
        }
    }
    with patch.object(c, "_encrypted_call", return_value=response):
        devices = list(c._iter_home_devices("us", 1, 10))
    assert devices[0].local_ip == "10.0.0.9"


def test_iter_home_devices_empty_when_no_result():
    c = _XiaomiCloudConnector()
    with patch.object(c, "_encrypted_call", return_value={"result": None}):
        assert list(c._iter_home_devices("us", 1, 10)) == []


def testiter_devices_walks_homes_then_devices():
    c = _XiaomiCloudConnector()
    target = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    with (
        patch.object(c, "_iter_homes", return_value=iter([{"id": 1, "uid": 10}])),
        patch.object(c, "_iter_home_devices", return_value=iter([target])) as ihd,
    ):
        devices = list(c.iter_devices("us"))
    assert devices == [target]
    ihd.assert_called_once_with("us", 1, 10)


def test_get_map_url_calls_the_given_endpoints_in_order():
    c = _XiaomiCloudConnector()
    with patch.object(
        c, "_encrypted_call", return_value={"result": {"url": "https://r"}}
    ) as call:
        assert (
            c.get_map_url("de", "robomap/1/2", ("/home/getmapfileurl",)) == "https://r"
        )
    assert call.call_args.args[0] == "https://de.api.io.mi.com/app/home/getmapfileurl"
    assert call.call_args.args[1] == {"data": '{"obj_name": "robomap/1/2"}'}


def test_get_map_url_skips_empty_response():
    c = _XiaomiCloudConnector()
    with patch.object(c, "_encrypted_call", side_effect=[None, {"result": {}}]):
        assert c.get_map_url("us", "obj", _ENDPOINTS) is None


def test_get_device_fault_texts_ignores_unparseable_code():
    c = _XiaomiCloudConnector()
    response = {
        "result": {
            "messages": [
                {
                    "title": "Bad code",
                    "params": {"body": {"value": ["not-an-int"]}},
                }
            ]
        }
    }
    with patch.object(c, "_encrypted_call", return_value=response):
        assert c.get_device_fault_texts("us", "did") == {}


def test_get_device_fault_texts_uses_extra_when_value_missing():
    c = _XiaomiCloudConnector()
    response = {
        "result": {
            "messages": [
                {
                    "title": "Extra fault",
                    "params": {"body": {"extra": [120]}},
                }
            ]
        }
    }
    with patch.object(c, "_encrypted_call", return_value=response):
        assert c.get_device_fault_texts("us", "did") == {120: "Extra fault"}


def test_encrypted_call_signs_and_decrypts_round_trip():
    c = _signed_connector()
    captured = {}

    def fake_post(url, headers, cookies, params, timeout):
        captured["params"] = params
        plaintext = json.dumps({"result": {"ok": True}})
        encrypted = _XiaomiCloudConnector._encrypt_rc4(
            c._signed_nonce(params["_nonce"]), plaintext
        )
        return _resp(text=encrypted)

    c._session = MagicMock()
    c._session.post.side_effect = fake_post
    result = c._encrypted_call("https://api.io.mi.com/app/v2/x", {"data": "{}"})
    assert result == {"result": {"ok": True}}
    assert "signature" in captured["params"]
    assert "_nonce" in captured["params"]
    assert captured["params"]["ssecurity"] == c._ssecurity


def test_encrypted_call_returns_none_on_non_200():
    c = _signed_connector()
    c._session = MagicMock()
    c._session.post.return_value = _resp(status=500)
    assert c._encrypted_call("https://api.io.mi.com/app/v2/x", {"data": "{}"}) is None


@pytest.mark.parametrize("status", [401, 403, 426])
def test_encrypted_call_raises_auth_error_on_auth_status(status):
    from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError

    c = _signed_connector()
    c._session = MagicMock()
    c._session.post.return_value = _resp(status=status)
    with pytest.raises(XiaomiCloudAuthError, match="rejected the session"):
        c._encrypted_call("https://api.io.mi.com/app/v2/x", {"data": "{}"})


def test_encrypted_call_expired_service_token_is_auth_error_even_when_strict():
    """Xiaomi reports an expired serviceToken as HTTP 426 with a plain JSON body."""
    from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError

    c = _signed_connector()
    c._session = MagicMock()
    c._session.post.return_value = _resp(
        status=426, text='{"code":0,"message":"SERVICETOKEN_EXPIRED"}'
    )
    with pytest.raises(XiaomiCloudAuthError, match="HTTP 426: SERVICETOKEN_EXPIRED"):
        c._encrypted_call(
            "https://api.io.mi.com/app/v2/x", {"data": "{}"}, raise_for_status=True
        )


@pytest.mark.parametrize("text", ["", "not json", '{"code":0}', '["x"]'])
def test_encrypted_call_auth_error_omits_reason_when_body_has_no_message(text):
    from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError

    c = _signed_connector()
    c._session = MagicMock()
    c._session.post.return_value = _resp(status=401, text=text)
    with pytest.raises(XiaomiCloudAuthError, match=r"\(HTTP 401\)$"):
        c._encrypted_call("https://api.io.mi.com/app/v2/x", {"data": "{}"})


def test_encrypted_call_raises_connection_error_when_strict():
    c = _signed_connector()
    c._session = MagicMock()
    c._session.post.return_value = _resp(status=502)
    with pytest.raises(XiaomiCloudConnectionError, match="HTTP 502"):
        c._encrypted_call(
            "https://api.io.mi.com/app/v2/x", {"data": "{}"}, raise_for_status=True
        )


def test_find_device_raises_connection_error_on_server_error():
    """A transient 5xx while listing homes must not read as 'device not found'."""
    c = _signed_connector()
    c._session = MagicMock()
    c._session.post.return_value = _resp(status=500)
    with pytest.raises(XiaomiCloudConnectionError):
        c.find_device("ABC", "us")


def test_signed_nonce_raises_without_ssecurity():
    import base64

    c = _XiaomiCloudConnector()
    c._ssecurity = None
    nonce = base64.b64encode(b"\x02" * 12).decode()
    with pytest.raises(XiaomiCloudError, match="ssecurity not set"):
        c._signed_nonce(nonce)


def test_gen_enc_params_raises_without_ssecurity():
    c = _XiaomiCloudConnector()
    c._ssecurity = None
    with pytest.raises(XiaomiCloudError, match="ssecurity not set"):
        c._gen_enc_params("https://api.io.mi.com/app/v2/x", "POST", "n", "n", {})


def test_gen_nonce_is_base64_decodable():
    import base64

    nonce = _XiaomiCloudConnector._gen_nonce(1_700_000_000_000)
    assert len(base64.b64decode(nonce)) == 12


def test_enc_signature_is_deterministic():
    sig1 = _XiaomiCloudConnector._enc_signature(
        "https://api.io.mi.com/app/v2/x", "POST", "nonce", {"a": "1"}
    )
    sig2 = _XiaomiCloudConnector._enc_signature(
        "https://api.io.mi.com/app/v2/x", "POST", "nonce", {"a": "1"}
    )
    assert sig1 == sig2


async def test_async_list_devices_filters_by_model_prefix(hass):
    cloud = XiaomiCloud(hass, "us")
    vacuum = XiaomiDeviceInfo("d", "x", "xiaomi.vacuum.d109gl", "abc", "us")
    lamp = XiaomiDeviceInfo("l", "lamp", "yeelink.light.1", "def", "us")
    with patch.object(
        cloud._connector, "iter_devices", return_value=iter([vacuum, lamp])
    ):
        devices = await cloud.async_list_devices(model_prefix="xiaomi.vacuum.")
    assert devices == [vacuum]


async def test_async_list_devices_prefix_matches_b108gl(hass):
    """The X20 (b108gl) must be discoverable by the same `xiaomi.vacuum.` prefix."""
    cloud = XiaomiCloud(hass, "us")
    x20 = XiaomiDeviceInfo("d2", "x20", "xiaomi.vacuum.b108gl", "abc", "us")
    lamp = XiaomiDeviceInfo("l", "lamp", "yeelink.light.1", "def", "us")
    with patch.object(cloud._connector, "iter_devices", return_value=iter([x20, lamp])):
        devices = await cloud.async_list_devices(model_prefix="xiaomi.vacuum.")
    assert devices == [x20]


async def test_async_list_devices_returns_all_without_prefix(hass):
    cloud = XiaomiCloud(hass, "us")
    vacuum = XiaomiDeviceInfo("d", "x", "xiaomi.vacuum.d109gl", "abc", "us")
    lamp = XiaomiDeviceInfo("l", "lamp", "yeelink.light.1", "def", "us")
    with patch.object(
        cloud._connector, "iter_devices", return_value=iter([vacuum, lamp])
    ):
        devices = await cloud.async_list_devices()
    assert devices == [vacuum, lamp]


async def test_async_resolve_device_caches_device(hass):
    cloud = XiaomiCloud(hass, "us")
    device = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    with patch.object(cloud._connector, "find_device", return_value=device):
        resolved = await cloud.async_resolve_device("abc")
    assert resolved is device
    assert cloud._device is device


async def test_async_fault_text_returns_none_when_not_logged_in(hass):
    cloud = XiaomiCloud(hass, "us")
    assert await cloud.async_fault_text(210009) is None


async def test_async_fault_text_returns_none_for_zero_code(hass):
    cloud = XiaomiCloud(hass, "us")
    cloud._logged_in = True
    cloud._device = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    assert await cloud.async_fault_text(0) is None


async def test_async_fault_text_queries_once_and_caches(hass):
    cloud = XiaomiCloud(hass, "us")
    cloud._logged_in = True
    cloud._device = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    with patch.object(
        cloud._connector,
        "get_device_fault_texts",
        return_value={210009: "Cannot return"},
    ) as fetch:
        first = await cloud.async_fault_text(210009)
        second = await cloud.async_fault_text(210009)
    assert first == "Cannot return"
    assert second == "Cannot return"
    fetch.assert_called_once()


async def test_async_fault_text_unmatched_code_not_requeried(hass):
    cloud = XiaomiCloud(hass, "us")
    cloud._logged_in = True
    cloud._device = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    with patch.object(
        cloud._connector, "get_device_fault_texts", return_value={}
    ) as fetch:
        assert await cloud.async_fault_text(999) is None
        assert await cloud.async_fault_text(999) is None
    fetch.assert_called_once()


async def test_async_fault_text_returns_none_on_connector_error(hass):
    cloud = XiaomiCloud(hass, "us")
    cloud._logged_in = True
    cloud._device = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    with patch.object(
        cloud._connector,
        "get_device_fault_texts",
        side_effect=XiaomiCloudError("boom"),
    ):
        assert await cloud.async_fault_text(210009) is None


def test_call_action_targets_mdotspec_endpoint():
    """The cloud action URL is the standard miot-spec endpoint for any model."""
    c = _signed_connector()
    captured = {}

    def fake_encrypted_call(url, params):
        captured["url"] = url
        captured["params"] = params
        return {"result": {"code": 0}}

    with patch.object(c, "_encrypted_call", side_effect=fake_encrypted_call):
        c.call_action("us", "did-42", siid=2, aiid=10, params=["x"])
    assert captured["url"] == "https://us.api.io.mi.com/app/miotspec/action"


def test_call_action_payload_carries_did_siid_aiid_in():
    """The payload is the generic miot-spec shape — no model-specific fields."""
    c = _signed_connector()
    captured = {}

    def fake_encrypted_call(url, params):
        captured["params"] = params
        return {"result": {"code": 0}}

    with patch.object(c, "_encrypted_call", side_effect=fake_encrypted_call):
        c.call_action("us", "did-42", siid=6, aiid=7, params=["a", "b"])
    # The outer `data` wraps an inner `params` object with the action call shape.
    inner = json.loads(captured["params"]["data"])["params"]
    assert inner == {"did": "did-42", "siid": 6, "aiid": 7, "in": ["a", "b"]}


def test_call_action_defaults_params_to_empty_list_when_none():
    """A None params (actions that take no input) becomes an empty `in` list."""
    c = _signed_connector()
    captured = {}

    def fake_encrypted_call(url, params):
        captured["params"] = params
        return {"result": {"code": 0}}

    with patch.object(c, "_encrypted_call", side_effect=fake_encrypted_call):
        c.call_action("us", "did-42", siid=6, aiid=7, params=None)
    inner = json.loads(captured["params"]["data"])["params"]
    assert inner["in"] == []


def test_call_action_returns_none_when_encrypted_call_returns_none():
    """A failed encrypted call (offline / 5xx) surfaces as None, not an exception."""
    c = _signed_connector()
    with patch.object(c, "_encrypted_call", return_value=None):
        assert c.call_action("us", "d", siid=2, aiid=1, params=None) is None


def test_call_action_returns_response_body_on_success():
    """A successful call returns the decoded JSON body to the caller verbatim."""
    c = _signed_connector()
    body = {"result": {"code": 0, "message": "ok"}}
    with patch.object(c, "_encrypted_call", return_value=body):
        assert c.call_action("us", "d", siid=2, aiid=1, params=None) == body


def test_every_model_action_round_trips_through_call_action(model):
    """For each supported model, every spec action survives the generic cloud path."""
    from custom_components.xiaomi_vacuum.spec import MODELS, is_miio_action

    spec = MODELS[model]
    actions = spec.actions
    pairs = [
        ("start_sweep", actions.start_sweep),
        ("stop_sweeping", actions.stop_sweeping),
        ("return_home", actions.return_home),
        ("start_only_sweep", actions.start_only_sweep),
        ("start_mop", actions.start_mop),
        ("start_sweep_mop", actions.start_sweep_mop),
        ("pause_sweeping", actions.pause_sweeping),
        ("continue_sweep", actions.continue_sweep),
        ("identify", actions.identify),
        ("start_dust_arrest", actions.start_dust_arrest),
        ("start_mop_wash", actions.start_mop_wash),
        ("start_dry", actions.start_dry),
        ("stop_mop_wash", actions.stop_mop_wash),
        ("stop_dry", actions.stop_dry),
    ]
    if spec.room_cleaning is not None:
        pairs += [("room_cleaning", a) for a in spec.room_cleaning.actions]
    # The cloud action endpoint carries MIoT actions; miIO commands stay local.
    pairs = [(n, a) for n, a in pairs if a is None or not is_miio_action(a)]
    c = _signed_connector()
    seen: list[tuple[int, int]] = []

    def fake_encrypted_call(url, params):
        inner = json.loads(params["data"])["params"]
        seen.append((inner["siid"], inner["aiid"]))
        assert inner["did"] == "did-test"
        assert inner["in"] == []
        assert url == "https://us.api.io.mi.com/app/miotspec/action"
        return {"result": {"code": 0}}

    with patch.object(c, "_encrypted_call", side_effect=fake_encrypted_call):
        for _name, addr in pairs:
            if addr is None:  # optional action the model doesn't have
                continue
            c.call_action("us", "did-test", addr["siid"], addr["aiid"], params=[])

    # Every non-None action of this model must have produced exactly one cloud
    # call carrying its own (siid, aiid) — proving the endpoint doesn't rewrite
    # or assume anything about the active model.
    expected = {
        (addr["siid"], addr["aiid"]) for _name, addr in pairs if addr is not None
    }
    assert set(seen) == expected
    # Each action called exactly once (no model-specific short-circuit / dedupe).
    # Counted per action, not per address: the X20+ resumes through its start
    # action, so two actions can share one address.
    assert len(seen) == sum(1 for _name, addr in pairs if addr is not None)


def test_response_key_names_lists_keys_without_values():
    assert response_key_names({"ssecurity": "S", "userId": 42}) == "ssecurity, userId"


def test_response_key_names_describes_empty_and_non_mapping_bodies():
    assert response_key_names({}) == "<empty>"
    assert response_key_names(["ssecurity"]) == "<list>"


async def test_restore_device_adopts_it_without_a_cloud_call(hass):
    cloud = XiaomiCloud(hass, "us")
    device = XiaomiDeviceInfo("d", "x", "m", "abc", "us")
    with patch.object(cloud._connector, "find_device") as find_device:
        cloud.restore_device(device)
    find_device.assert_not_called()
    assert cloud.device is device


# --- silent session refresh (passToken) ---------------------------------


def _refreshable_connector(sess):
    c = _connector_with_session(sess)
    c.restore_session("old-ssec", "42", "old-tok", pass_token="PASS", device_id="dev01")
    return c


def test_restore_session_adopts_device_id():
    c = _XiaomiCloudConnector()
    c.restore_session("s", "42", "t", pass_token="PASS", device_id="dev01")
    assert c.device_id == "dev01"
    assert c._session.cookies.get("deviceId", domain="xiaomi.com") == "dev01"


def test_refresh_session_trades_pass_token_for_new_session():
    sess = MagicMock()
    login = '&&&START&&&{"code":0,"ssecurity":"new-ssec","location":"https://loc"}'
    sess.get.side_effect = [
        _resp(text=login),
        _resp(cookies={"serviceToken": "new-tok"}),
    ]
    c = _refreshable_connector(sess)

    assert c.refresh_session() is True

    assert (c.ssecurity, c.service_token, c.pass_token) == (
        "new-ssec",
        "new-tok",
        "PASS",
    )
    _, kwargs = sess.get.call_args_list[0]
    assert kwargs["cookies"] == {"userId": "42", "passToken": "PASS"}
    assert kwargs["params"] == {"sid": "xiaomiio", "_json": "true"}


def test_refresh_session_adopts_a_rotated_pass_token():
    sess = MagicMock()
    login = '{"ssecurity":"new-ssec","location":"https://loc","passToken":"PASS2"}'
    sess.get.side_effect = [_resp(text=login), _resp(cookies={"serviceToken": "t"})]
    c = _refreshable_connector(sess)
    assert c.refresh_session() is True
    assert c.pass_token == "PASS2"


@pytest.mark.parametrize(
    "login",
    [
        # Expired passToken: Xiaomi answers with the password-login challenge.
        '&&&START&&&{"code":70016,"_sign":"x","location":"","ssecurity":""}',
        '{"code":70016}',
        "[]",
    ],
    ids=["challenge", "no-fields", "not-an-object"],
)
def test_refresh_session_declined_keeps_old_session(login):
    sess = MagicMock()
    sess.get.return_value = _resp(text=login)
    c = _refreshable_connector(sess)
    assert c.refresh_session() is False
    assert (c.ssecurity, c.service_token) == ("old-ssec", "old-tok")
    assert sess.get.call_count == 1


def test_refresh_session_keeps_old_session_when_token_fetch_fails():
    sess = MagicMock()
    login = '{"ssecurity":"new-ssec","location":"https://loc"}'
    sess.get.side_effect = [_resp(text=login), _resp(status=403)]
    c = _refreshable_connector(sess)
    assert c.refresh_session() is False
    assert (c.ssecurity, c.service_token) == ("old-ssec", "old-tok")


def test_refresh_session_without_pass_token_makes_no_request():
    sess = MagicMock()
    c = _connector_with_session(sess)
    c.restore_session("s", "42", "t")
    assert c.refresh_session() is False
    sess.get.assert_not_called()


def test_refresh_session_http_error_is_a_connection_error():
    sess = MagicMock()
    sess.get.return_value = _resp(status=503)
    c = _refreshable_connector(sess)
    with pytest.raises(XiaomiCloudConnectionError, match="HTTP 503"):
        c.refresh_session()


def _expiring_call(cloud, result="ok"):
    """A connector call the cloud rejects until the session has been refreshed."""
    from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError

    def call():
        if cloud._connector.service_token == "old-tok":
            msg = "expired"
            raise XiaomiCloudAuthError(msg)
        return result

    return MagicMock(side_effect=call)


def _fake_refresh(cloud, *, ok=True):
    def refresh():
        if ok:
            cloud._connector._service_token = "new-tok"
            cloud._connector._ssecurity = "new-ssec"
        return ok

    return patch.object(cloud._connector, "refresh_session", side_effect=refresh)


async def test_run_refreshes_expired_session_and_retries(hass):
    cloud = XiaomiCloud.from_session(
        hass, "de", "old-ssec", "old-tok", "42", pass_token="PASS", device_id="dev01"
    )
    stored = MagicMock()
    cloud.on_session_refreshed = stored
    call = _expiring_call(cloud)

    with _fake_refresh(cloud) as refresh:
        assert await cloud._run(call) == "ok"

    assert call.call_count == 2
    refresh.assert_called_once()
    stored.assert_called_once_with(
        {
            "ssecurity": "new-ssec",
            "service_token": "new-tok",
            "user_id": "42",
            "pass_token": "PASS",
            "device_id": "dev01",
        }
    )


async def test_run_concurrent_calls_refresh_only_once(hass):
    import asyncio

    cloud = XiaomiCloud.from_session(hass, "de", "s", "old-tok", "42", pass_token="P")
    call = _expiring_call(cloud)
    with _fake_refresh(cloud) as refresh:
        results = await asyncio.gather(*(cloud._run(call) for _ in range(4)))
    assert results == ["ok"] * 4
    refresh.assert_called_once()


async def test_run_raises_auth_error_when_refresh_is_declined_and_stops_asking(hass):
    from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError

    cloud = XiaomiCloud.from_session(hass, "de", "s", "old-tok", "42", pass_token="P")
    stored = MagicMock()
    cloud.on_session_refreshed = stored
    call = _expiring_call(cloud)
    with _fake_refresh(cloud, ok=False) as refresh:
        for _ in range(3):
            with pytest.raises(XiaomiCloudAuthError):
                await cloud._run(call)
    refresh.assert_called_once()
    stored.assert_not_called()


async def test_run_without_pass_token_raises_auth_error_untouched(hass):
    from custom_components.xiaomi_vacuum.cloud import XiaomiCloudAuthError

    cloud = XiaomiCloud.from_session(hass, "de", "s", "old-tok", "42")
    with (
        patch.object(cloud._connector, "refresh_session") as refresh,
        pytest.raises(XiaomiCloudAuthError),
    ):
        await cloud._run(_expiring_call(cloud))
    refresh.assert_not_called()


def test_cloud_session_data_keeps_stored_pass_token_when_session_has_none():
    from custom_components.xiaomi_vacuum.data import cloud_session_data

    base = {"ssecurity": "S", "service_token": "T", "user_id": "U"}
    assert cloud_session_data(base) == {
        "cloud_ssecurity": "S",
        "cloud_service_token": "T",
        "cloud_user_id": "U",
    }
    assert cloud_session_data({**base, "pass_token": "P", "device_id": "d"}) == {
        "cloud_ssecurity": "S",
        "cloud_service_token": "T",
        "cloud_user_id": "U",
        "cloud_pass_token": "P",
        "cloud_device_id": "d",
    }


_X20_MAX_FAULT_EVENT = D109GL.fault_event


def test_get_device_fault_messages_returns_only_sanitized_fault_events():
    """Cloud history must be read-only and omit non-fault messages and secrets."""
    connector = _XiaomiCloudConnector()
    response = {
        "result": {
            "messages": [
                {
                    "title": "Insufficient water. Refill the water tank in time",
                    "ctime": 1794441000,
                    "params": {"body": {"event": "2.3", "value": [100025]}},
                    "did": "private-device-id",
                },
                {
                    "title": "Cleaning completed",
                    "params": {"body": {"event": "2.2", "value": []}},
                },
                {
                    "title": "Dock unavailable",
                    "params": {"body": {"event": "2.3", "value": [210009]}},
                },
            ]
        }
    }
    with patch.object(connector, "_encrypted_call", return_value=response) as call:
        events = connector.get_device_fault_messages(
            "de", "device-id", _X20_MAX_FAULT_EVENT, limit=20
        )
    assert events == [
        {
            "code": 100025,
            "text": "Insufficient water. Refill the water tank in time",
            "timestamp": 1794441000,
        },
        {"code": 210009, "text": "Dock unavailable"},
    ]
    payload = json.loads(call.call_args.args[1]["data"])
    assert payload["force_read"] is False
    assert payload["limit"] == 20
    assert "private-device-id" not in str(events)


def test_get_device_fault_messages_handles_malformed_feed():
    connector = _XiaomiCloudConnector()
    with patch.object(connector, "_encrypted_call", return_value={"result": {}}):
        assert (
            connector.get_device_fault_messages("de", "did", _X20_MAX_FAULT_EVENT) == []
        )


def test_fault_history_limits_results_and_requests_strict_http_status():
    connector = _XiaomiCloudConnector()
    message = {"params": {"body": {"event": "2.3", "value": [100025]}}}
    response = {"result": {"messages": [message] * 60}}
    with patch.object(connector, "_encrypted_call", return_value=response) as call:
        assert (
            len(
                connector.get_device_fault_messages(
                    "de", "did", _X20_MAX_FAULT_EVENT, 100
                )
            )
            == 50
        )
    assert json.loads(call.call_args.args[1]["data"])["limit"] == 50
    assert call.call_args.kwargs["raise_for_status"] is True


def test_fault_history_skips_invalid_messages():
    connector = _XiaomiCloudConnector()
    messages = [
        None,
        {"params": []},
        *[
            {"params": {"body": {"event": "2.3", "value": [code]}}}
            for code in (False, -1, 0, "invalid", float("inf"), 1.5)
        ],
        {"params": {"body": {"event": "2.3", "extra": ["100025"]}}, "time": 123},
    ]
    with patch.object(
        connector, "_encrypted_call", return_value={"result": {"messages": messages}}
    ):
        assert connector.get_device_fault_messages(
            "de", "did", _X20_MAX_FAULT_EVENT
        ) == [{"code": 100025, "timestamp": 123}]


def test_fault_history_keeps_only_the_model_fault_event():
    connector = _XiaomiCloudConnector()
    messages = [
        {"title": "Dry complete", "params": {"body": {"event": "2.3", "value": [7]}}},
        {"title": "Fault", "params": {"body": {"event": "2.2", "value": [24]}}},
    ]
    with patch.object(
        connector, "_encrypted_call", return_value={"result": {"messages": messages}}
    ):
        events = connector.get_device_fault_messages(
            "de", "did", {"siid": 2, "eiid": 2}
        )
    assert events == [{"code": 24, "text": "Fault"}]

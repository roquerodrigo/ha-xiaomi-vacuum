"""Synchronous connector of the Xiaomi cloud: sign-in and signed calls."""

import json
import random
import time
from dataclasses import replace
from http import HTTPStatus
from typing import TYPE_CHECKING, cast

import requests

from ..models import CloudSessionTokens, XiaomiCloudDevice
from .encryption import decrypt, encrypt_params, generate_nonce, sign_nonce
from .exceptions import (
    XiaomiCloudAuthError,
    XiaomiCloudConnectionError,
    XiaomiCloudError,
)
from .parsers import parse_fault_message
from .redaction import response_key_names

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ..models import FaultEvent, JsonObject, JsonValue
    from ..spec import MiotEventAddress
    from .responses import DevicesResult, HomeEntry, HomesResult, MapUrlResult, QrStart

_HTTP_OK = int(HTTPStatus.OK)
# Xiaomi answers an expired ``serviceToken`` with 426 and a plain-text
# ``{"code":0,"message":"SERVICETOKEN_EXPIRED"}`` body — not 401/403.
_HTTP_AUTH_STATUSES = frozenset(
    {
        int(HTTPStatus.UNAUTHORIZED),
        int(HTTPStatus.FORBIDDEN),
        int(HTTPStatus.UPGRADE_REQUIRED),
    }
)
# What ``serviceLogin`` answers when it wants the password or a QR code.
_LOGIN_CHALLENGE_CODE = 70016
_TIMEOUT_SECONDS = 10
_COOKIE_DOMAINS = ("mi.com", "xiaomi.com")
_SERVICE_LOGIN_URL = "https://account.xiaomi.com/pass/serviceLogin"
_QR_LOGIN_URL = "https://account.xiaomi.com/longPolling/loginUrl"
_MAX_FAULT_MESSAGES = 50


class XiaomiCloudConnector:
    """Holds the session of a Xiaomi account and makes its requests, in a thread."""

    def __init__(self, tokens: CloudSessionTokens | None = None) -> None:
        """Start with a stored session, or with none until somebody signs in."""
        self._agent = _generate_agent()
        self._session = requests.session()
        self._device_id = (tokens and tokens.device_id) or _generate_device_id()
        for domain in _COOKIE_DOMAINS:
            self._session.cookies.set("sdkVersion", "accountsdk-18.8.15", domain=domain)
            self._session.cookies.set("deviceId", self._device_id, domain=domain)
        self._tokens = tokens
        self._map_endpoints = [
            "/v2/home/get_interim_file_url",
            "/v2/home/get_interim_file_url_pro",
        ]

    def close(self) -> None:
        """Close the connections, which another request would open again."""
        self._session.close()

    @property
    def tokens(self) -> CloudSessionTokens | None:
        """The session in use, or ``None`` before a sign-in."""
        return self._tokens

    def adopt_login(
        self, ssecurity: str, service_token: str, user_id: str, pass_token: str | None
    ) -> None:
        """Use the session a QR code has just issued to this client."""
        self._tokens = CloudSessionTokens(
            ssecurity=ssecurity,
            service_token=service_token,
            user_id=user_id,
            pass_token=pass_token,
            device_id=self._device_id,
        )

    def refresh_session(self) -> None:
        """
        Trade the long-lived ``passToken`` for a fresh session, without a QR scan.

        The ``serviceToken`` lives for weeks; the ``passToken`` issued by the
        same login outlives it and lets ``serviceLogin`` hand out a new session.

        Only a login challenge means that somebody has to sign in, and raises
        ``XiaomiCloudAuthError``. Anything else may work later: a server in
        trouble, half an answer, or a code nobody has seen yet.
        """
        tokens = self._tokens
        if tokens is None or not tokens.pass_token:
            msg = "The Xiaomi session cannot be renewed: there is no pass token"
            raise XiaomiCloudAuthError(msg)
        response = self._session.get(
            _SERVICE_LOGIN_URL,
            params={"sid": "xiaomiio", "_json": "true"},
            cookies={"userId": tokens.user_id, "passToken": tokens.pass_token},
            timeout=_TIMEOUT_SECONDS,
        )
        if response.status_code != _HTTP_OK:
            msg = f"Session refresh failed with HTTP {response.status_code}"
            raise XiaomiCloudConnectionError(msg)
        body = _load_login_answer(response.text)
        if not isinstance(body, dict):
            msg = "Session refresh returned an unexpected payload"
            raise XiaomiCloudConnectionError(msg)
        ssecurity = body.get("ssecurity")
        location = body.get("location")
        if not (isinstance(ssecurity, str) and ssecurity) or not (
            isinstance(location, str) and location
        ):
            code = body.get("code")
            if code == _LOGIN_CHALLENGE_CODE or body.get("notificationUrl"):
                msg = "Xiaomi no longer accepts the stored login"
                raise XiaomiCloudAuthError(msg)
            msg = (
                f"Session refresh returned no session: code={code} "
                f"keys={response_key_names(body)}"
            )
            raise XiaomiCloudConnectionError(msg)
        pass_token = body.get("passToken")
        if isinstance(pass_token, str) and pass_token:
            # The old one is spent, so the new one is kept even if what follows fails.
            tokens = replace(tokens, pass_token=pass_token, device_id=self._device_id)
            self._tokens = tokens
        service_token = self._fetch_service_token(location)
        if service_token is None:
            msg = "Session refresh failed: Xiaomi issued no service token"
            raise XiaomiCloudConnectionError(msg)
        self._tokens = replace(tokens, ssecurity=ssecurity, service_token=service_token)

    def start_qr_login(self) -> tuple[bytes, str, int]:
        """Request a fresh QR code; returns (png_bytes, long_polling_url, timeout_s)."""
        response = self._session.get(
            _QR_LOGIN_URL,
            params={
                "_qrsize": "240",
                "qs": "%3Fsid%3Dxiaomiio%26_json%3Dtrue",
                "callback": "https://sts.api.io.mi.com/sts",
                "_hasLogo": "false",
                "sid": "xiaomiio",
                "serviceParam": "",
                "_locale": "en_US",
                "_dc": str(int(time.time() * 1000)),
            },
            timeout=_TIMEOUT_SECONDS,
        )
        if response.status_code != _HTTP_OK:
            msg = f"QR login start failed with HTTP {response.status_code}"
            raise XiaomiCloudConnectionError(msg)
        raw_body = _load_login_answer(response.text)
        body = cast("QrStart", raw_body if isinstance(raw_body, dict) else {})
        qr_url = body.get("qr")
        long_polling_url = body.get("lp")
        if not qr_url or not long_polling_url:
            msg = "QR login start returned an unexpected payload"
            raise XiaomiCloudError(msg)
        image = self._session.get(qr_url, timeout=_TIMEOUT_SECONDS).content
        return image, long_polling_url, body.get("timeout", 60)

    def _fetch_service_token(self, location: str) -> str | None:
        response = self._session.get(
            location,
            headers={"content-type": "application/x-www-form-urlencoded"},
            timeout=_TIMEOUT_SECONDS,
        )
        if response.status_code != _HTTP_OK:
            return None
        return response.cookies.get("serviceToken") or None

    def find_device(
        self, token: str, country: str, known_as: frozenset[str]
    ) -> XiaomiCloudDevice | None:
        """
        Find a vacuum by its local token, or else by its device id or MAC address.

        ``known_as`` has these last ones. A vacuum found by them has another token.
        """
        paired_again = None
        for device in self.iter_devices(country):
            if device.token.casefold() == token.casefold():
                return device
            if device.device_id in known_as or device.mac in known_as:
                paired_again = device
        return paired_again

    def iter_devices(self, country: str) -> Iterator[XiaomiCloudDevice]:
        """Yield every device of every home (own and shared) in the country."""
        for home in self._iter_homes(country):
            yield from self._iter_home_devices(
                country, int(home["id"]), int(home["uid"])
            )

    def _iter_homes(self, country: str) -> Iterator[HomeEntry]:
        response = self._call(
            country,
            "/v2/homeroom/gethome",
            {
                "fg": True,
                "fetch_share": True,
                "fetch_share_dev": True,
                "limit": 300,
                "app_ver": 7,
            },
            strict=True,
        )
        result = cast("HomesResult", (response or {}).get("result") or {})
        for homes in (result.get("homelist"), result.get("share_home_list")):
            yield from homes or []

    def _iter_home_devices(
        self, country: str, home_id: int, owner_id: int
    ) -> Iterator[XiaomiCloudDevice]:
        response = self._call(
            country,
            "/v2/home/home_device_list",
            {
                "home_id": home_id,
                "home_owner": owner_id,
                "limit": 200,
                "get_split_device": True,
                "support_smart_home": True,
            },
            strict=True,
        )
        result = cast("DevicesResult", (response or {}).get("result") or {})
        for device in result.get("device_info") or []:
            yield XiaomiCloudDevice(
                device_id=device["did"],
                name=device["name"],
                model=device["model"],
                token=device["token"],
                country=country,
                local_ip=device.get("localip") or device.get("local_ip"),
                mac=device.get("mac"),
            )

    def get_map_url(self, country: str, map_obj_name: str) -> str | None:
        """Resolve a `map-obj-name` (from MIoT) to a temporary HTTPS download URL."""
        # Which one works depends on the model, so the last that did goes first.
        for endpoint in tuple(self._map_endpoints):
            response = self._call(country, endpoint, {"obj_name": map_obj_name})
            if not response:
                continue
            result = cast("MapUrlResult", response.get("result") or {})
            if url_value := result.get("url"):
                self._map_endpoints.remove(endpoint)
                self._map_endpoints.insert(0, endpoint)
                return url_value
        return None

    def get_map_bytes(self, map_url: str) -> bytes | None:
        """Download the raw binary map from the temporary URL."""
        response = self._session.get(map_url, timeout=_TIMEOUT_SECONDS)
        if response.status_code != _HTTP_OK:
            return None
        return response.content

    def call_action(
        self, country: str, did: str, siid: int, aiid: int, params: list[str] | None
    ) -> JsonObject | None:
        """
        Invoke a MIoT action through the cloud (reliable TCP) instead of local UDP.

        Local miio actions on Xiaomi vacuums frequently hit ``-9999 user ack
        timeout`` on flaky Wi-Fi; the Mi Home app sidesteps this by issuing
        actions over the cloud HTTP API. We replicate that path here so
        multi-step flows (e.g. the S20+ room-clean) succeed reliably. Payload
        shape matches what the app sends (captured): ``{"params": {did, siid,
        aiid, in}}``.
        """
        payload: JsonObject = {
            "did": did,
            "siid": siid,
            "aiid": aiid,
            "in": [*(params or [])],
        }
        return self._call(country, "/miotspec/action", {"params": payload}) or None

    def get_fault_events(
        self,
        country: str,
        did: str,
        fault_event: MiotEventAddress,
        limit: int = _MAX_FAULT_MESSAGES,
    ) -> list[FaultEvent]:
        """Return the latest faults of the feed, without marking them as read."""
        limit = min(_MAX_FAULT_MESSAGES, max(1, limit))
        event_id = f"{fault_event['siid']}.{fault_event['eiid']}"
        messages = self._get_messages(country, did, limit)
        events = (parse_fault_message(item, event_id=event_id) for item in messages)
        return [event for event in events if event is not None][:limit]

    def get_fault_texts(self, country: str, did: str) -> dict[int, str]:
        """Map the fault codes of the feed to their localized text."""
        texts: dict[int, str] = {}
        for message in self._get_messages(country, did, _MAX_FAULT_MESSAGES):
            event = parse_fault_message(message, event_id=None)
            if event is not None and (text := event.get("text")):
                texts.setdefault(event["code"], text)
        return texts

    def _get_messages(self, country: str, did: str, limit: int) -> list[JsonValue]:
        response = self._call(
            country,
            "/v2/message/v2/list",
            {
                "did": did,
                "type": 6,
                "timestamp": 0,
                "limit": limit,
                "force_read": False,
            },
            strict=True,
        )
        result = response.get("result") if isinstance(response, dict) else None
        messages = result.get("messages") if isinstance(result, dict) else None
        return messages if isinstance(messages, list) else []

    def _call(
        self,
        country: str,
        path: str,
        data: JsonObject,
        *,
        strict: bool = False,
    ) -> JsonObject | None:
        """
        Make a signed request and return its answer.

        An HTTP error returns ``None``. A ``strict`` request raises for it and for
        an answer without a result, which must not pass for an empty one.
        """
        tokens = self._tokens
        if tokens is None:
            msg = "Failed to sign a request: nobody has signed in"
            raise XiaomiCloudError(msg)
        prefix = "" if country == "cn" else f"{country}."
        url = f"https://{prefix}api.io.mi.com/app{path}"
        nonce = generate_nonce(round(time.time() * 1000))
        response = self._session.post(
            url,
            headers={
                "Accept-Encoding": "identity",
                "User-Agent": self._agent,
                "Content-Type": "application/x-www-form-urlencoded",
                "x-xiaomi-protocal-flag-cli": "PROTOCAL-HTTP2",
                "MIOT-ENCRYPT-ALGORITHM": "ENCRYPT-RC4",
            },
            cookies={
                "userId": tokens.user_id,
                "yetAnotherServiceToken": tokens.service_token,
                "serviceToken": tokens.service_token,
                "locale": "en_GB",
                "timezone": "GMT+02:00",
                "is_daylight": "1",
                "dst_offset": "3600000",
                "channel": "MI_APP_STORE",
            },
            params=encrypt_params(
                url,
                {"data": json.dumps(data)},
                ssecurity=tokens.ssecurity,
                nonce=nonce,
            ),
            timeout=_TIMEOUT_SECONDS,
        )
        if response.status_code in _HTTP_AUTH_STATUSES:
            msg = (
                "Xiaomi cloud rejected the session "
                f"(HTTP {response.status_code}{_rejection_reason(response)})"
            )
            raise XiaomiCloudAuthError(msg)
        if response.status_code != _HTTP_OK:
            if strict:
                msg = f"Xiaomi cloud returned HTTP {response.status_code} for {path}"
                raise XiaomiCloudConnectionError(msg)
            return None
        content = decrypt(sign_nonce(tokens.ssecurity, nonce), response.text)
        answer = cast("JsonObject", json.loads(content))
        if strict and (answer.get("code", 0) != 0 or "result" not in answer):
            msg = f"Xiaomi cloud answered {path} with code {answer.get('code')}"
            raise XiaomiCloudConnectionError(msg)
        return answer


def _rejection_reason(response: requests.Response) -> str:
    try:
        body = json.loads(response.text)
    except ValueError:
        return ""
    message = body.get("message") if isinstance(body, dict) else None
    return f": {message}" if isinstance(message, str) and message else ""


def _load_login_answer(text: str) -> JsonValue:
    """Return an answer of the account server, which prefixes its JSON."""
    return cast("JsonValue", json.loads(text.replace("&&&START&&&", "")))


def _generate_agent() -> str:
    agent_id = "".join(chr(random.randint(65, 69)) for _ in range(13))  # noqa: S311
    random_text = "".join(chr(random.randint(97, 122)) for _ in range(18))  # noqa: S311
    return f"{random_text}-{agent_id} APP/com.xiaomi.mihome APPV/10.5.201"


def _generate_device_id() -> str:
    return "".join(chr(random.randint(97, 122)) for _ in range(6))  # noqa: S311

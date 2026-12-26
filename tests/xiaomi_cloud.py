"""The Xiaomi cloud as the integration sees it: only the HTTP requests are replaced."""

import asyncio
import base64
import hashlib
import json
import threading
from collections import Counter
from contextlib import asynccontextmanager, contextmanager
from http.cookies import SimpleCookie
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

import requests
from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4
from cryptography.hazmat.primitives.ciphers import Cipher
from requests.cookies import cookiejar_from_dict

if TYPE_CHECKING:
    from collections.abc import Generator

    import aiohttp

    from .vacuum_device import FakeVacuum

USER_ID = "1000000001"
SSECURITY = base64.b64encode(b"first-ssecurity!").decode()
SERVICE_TOKEN = "first-service-token"
PASS_TOKEN = "first-pass-token"
CLIENT_ID = "abcdef"
MAP_URL = "https://maps.example.com/map.bin?signature=signed"

QR_START = {
    "qr": "https://account.xiaomi.com/qr.png",
    "lp": "https://account.xiaomi.com/longPolling/lp",
    "timeout": 60,
}

#: What a refused ``passToken`` is answered with: the password login challenge.
REFUSAL = {"code": 70016, "_sign": "x", "location": "", "ssecurity": ""}

#: Each endpoint, by what it is for. ``sign_in`` spends the login of the account.
_ENDPOINTS = {
    "/pass/serviceLogin": "sign_in",
    "/sts": "service_token",
    "/longPolling/loginUrl": "qr_start",
    "/qr.png": "qr_image",
    "/longPolling/lp": "scan",
    "/app/v2/homeroom/gethome": "homes",
    "/app/v2/home/home_device_list": "devices",
    "/app/v2/home/get_interim_file_url": "map_url",
    "/app/v2/home/get_interim_file_url_pro": "map_url_pro",
    "/map.bin": "map_download",
    "/app/v2/message/v2/list": "messages",
    "/app/miotspec/action": "action",
}


def _rc4(key: bytes, data: bytes) -> bytes:
    stream = Cipher(ARC4(key), mode=None).encryptor()
    stream.update(bytes(1024))
    return stream.update(data)


def _response(status: int, text: str = "", cookies: dict | None = None):
    response = requests.Response()
    response.status_code = status
    response._content = text.encode()
    response.encoding = "utf-8"
    response.cookies = cookiejar_from_dict(cookies or {})
    return response


class FakeSignIn:
    """The aiohttp session of a sign-in, which waits for somebody to scan the code."""

    def __init__(self, cloud: FakeXiaomiCloud) -> None:
        self._cloud = cloud
        self.is_detached = False
        self.timeouts: dict[str, float | None] = {}

    @asynccontextmanager
    async def get(self, url: str, *, timeout: aiohttp.ClientTimeout, **_kwargs: Any):  # noqa: ASYNC109
        purpose = _ENDPOINTS[urlsplit(url).path]
        self._cloud.requests[purpose] += 1
        self.timeouts[purpose] = timeout.total
        # An answer never comes in the same step of the event loop.
        await asyncio.sleep(0)
        if purpose == "scan":
            await self._cloud.scanned.wait()
        failure = self._cloud.failures.get(purpose)
        if isinstance(failure, Exception):
            raise failure
        response = SimpleNamespace(status=200, cookies=SimpleCookie())
        if isinstance(failure, int):
            response.status = failure
        elif purpose == "scan":
            body = failure or json.dumps(self._cloud.new_session())
            response.text = AsyncMock(return_value=f"&&&START&&&{body}")
        else:
            token = self._cloud._service_token_of(urlsplit(url).query)
            response.cookies["serviceToken"] = token
        yield response

    def detach(self) -> None:
        self.is_detached = True


class FakeXiaomiCloud:
    """An account with one home, which counts every request by its purpose."""

    def __init__(self, *vacuums: FakeVacuum) -> None:
        self.vacuums = list(vacuums)
        self.ssecurity = SSECURITY
        self.service_token = SERVICE_TOKEN
        self.pass_token = PASS_TOKEN
        self.region = "de"
        #: Tokens of the vacuums that do not have the usual one, by device id.
        self.tokens: dict[str, str] = {}
        self.map_blob: bytes | None = None
        #: The endpoint that knows the map; the other one answers without a URL.
        self.map_endpoint = "map_url_pro"
        self.messages: list[dict[str, Any]] = []
        self.requests: Counter[str] = Counter()
        self.actions: list[dict[str, Any]] = []
        #: What an endpoint answers instead: an exception, a status, a body, or the
        #: JSON inside an encrypted body.
        self.failures: dict[str, Exception | int | str | dict | list] = {}
        self.sessions = 1
        self.user_id = USER_ID
        #: Set when somebody scans the QR code.
        self.scanned = asyncio.Event()
        self.scanned.set()
        self.sign_in_sessions: list[FakeSignIn] = []
        #: How long each request waits for an answer, in seconds.
        self.timeouts: set[Any] = set()
        #: Sessions of requests that made a request and were not closed.
        self.open_sessions: set[requests.Session] = set()

    def expire_service_token(self) -> None:
        """Reject the token in use, as Xiaomi does after some weeks."""
        self.service_token = "expired-and-replaced"

    @property
    def sign_ins(self) -> int:
        return self.requests["sign_in"]

    def answer(self, url: str, **kwargs: Any) -> requests.Response:
        parts = urlsplit(url)
        purpose = _ENDPOINTS[parts.path]
        self.requests[purpose] += 1
        failure = self.failures.get(purpose) or self.failures.get("*")
        if isinstance(failure, Exception):
            raise failure
        if isinstance(failure, int):
            return _response(failure, "upstream trouble")
        if isinstance(failure, str):
            return _response(200, failure)
        match purpose:
            case "sign_in":
                response = self._sign_in(kwargs["cookies"])
            case "service_token":
                token = self._service_token_of(parts.query)
                response = _response(200, "ok", {"serviceToken": token})
            case "qr_start":
                response = _response(200, f"&&&START&&&{json.dumps(QR_START)}")
            case "qr_image":
                response = _response(200, "PNG")
            case "map_download":
                response = _response(200)
                response._content = self.map_blob
            case _:
                response = self._api_call(purpose, parts, kwargs)
        return response

    def new_session(self) -> dict[str, Any]:
        """Issue a session, rotating every token as a sign-in does."""
        self.sessions += 1
        self.ssecurity = base64.b64encode(
            f"ssecurity-{self.sessions:06d}".encode()
        ).decode()
        self.service_token = f"service-token-{self.sessions}"
        self.pass_token = f"pass-token-{self.sessions}"
        return {
            "code": 0,
            "ssecurity": self.ssecurity,
            "userId": int(self.user_id),
            "passToken": self.pass_token,
            "location": (
                "https://sts.api.io.mi.com/sts?d=wb&nonce=secret-nonce"
                f"&login={self.sessions}"
            ),
        }

    def _service_token_of(self, query: str) -> str:
        """Return the token of a login, which a later one does not change."""
        login = parse_qs(query).get("login")
        return f"service-token-{login[0]}" if login else self.service_token

    def _sign_in(self, cookies: dict[str, str]) -> requests.Response:
        accepted = cookies == {"userId": self.user_id, "passToken": self.pass_token}
        body = self.new_session() if accepted else REFUSAL
        return _response(200, f"&&&START&&&{json.dumps(body)}")

    def _api_call(self, purpose: str, parts: Any, kwargs: Any) -> requests.Response:
        fields = kwargs["params"]
        if kwargs["cookies"]["serviceToken"] != self.service_token:
            return _response(426, '{"code":0,"message":"SERVICETOKEN_EXPIRED"}')
        assert fields["ssecurity"] == self.ssecurity
        key = hashlib.sha256(
            base64.b64decode(self.ssecurity) + base64.b64decode(fields["_nonce"])
        ).digest()
        data = json.loads(_rc4(key, base64.b64decode(fields["data"])))
        region = parts.netloc.removesuffix("api.io.mi.com").removesuffix(".") or "cn"
        answer = self.failures.get(purpose) or self._result(purpose, data, region)
        body = json.dumps(answer).encode()
        return _response(200, base64.b64encode(_rc4(key, body)).decode())

    def _result(self, purpose: str, data: Any, region: str) -> dict[str, Any]:
        if purpose == "homes":
            return {
                "code": 0,
                "result": {"homelist": [{"id": "7", "uid": self.user_id}]},
            }
        if purpose == "devices":
            listed = self.vacuums if region == self.region else []
            return {
                "code": 0,
                "result": {
                    "device_info": [
                        {
                            "did": vacuum.device_id,
                            "name": vacuum.name,
                            "model": vacuum.model,
                            "token": self.tokens.get(vacuum.device_id, "0" * 32),
                            "localip": vacuum.host,
                            "mac": vacuum.mac,
                        }
                        for vacuum in listed
                    ]
                },
            }
        if purpose == "messages":
            return {"code": 0, "result": {"messages": self.messages}}
        if purpose == "action":
            self.actions.append(data["params"])
            return {"code": 0, "message": "ok"}
        if self.map_blob is not None and purpose == self.map_endpoint:
            return {"code": 0, "result": {"url": MAP_URL}}
        return {"code": 0, "result": {}}


class RequestGate:
    """Holds the answers to the requests of one purpose until the test lets them go."""

    def __init__(self, server: FakeXiaomiCloud, purpose: str) -> None:
        self.is_reached = threading.Event()
        self._is_open = threading.Event()
        self._purpose = purpose
        self._answer = server.answer
        server.answer = self._hold

    def open(self) -> None:
        self._is_open.set()

    async def wait(self, hass) -> None:
        """Wait until an answer is held."""
        assert await hass.async_add_import_executor_job(self.is_reached.wait, 10)

    def _hold(self, url, **kwargs):
        try:
            return self._answer(url, **kwargs)
        finally:
            if _ENDPOINTS[urlsplit(url).path] == self._purpose:
                self.is_reached.set()
                self._is_open.wait(10)


@contextmanager
def online(cloud: FakeXiaomiCloud) -> Generator[None]:
    """Answer the HTTP requests of the integration with a fake cloud."""

    def request(self, method, url, **kwargs):
        cloud.open_sessions.add(self)
        cloud.timeouts.add(kwargs.get("timeout"))
        return cloud.answer(url, **kwargs)

    def close(self):
        cloud.open_sessions.discard(self)

    def create_session(_hass, *, auto_cleanup):
        # A session of its own, and never closed: Home Assistant forbids it.
        assert auto_cleanup is False
        session = FakeSignIn(cloud)
        cloud.sign_in_sessions.append(session)
        return session

    with (
        patch.object(requests.Session, "request", request),
        patch.object(requests.Session, "close", close),
        patch(
            "custom_components.xiaomi_vacuum.cloud.client.async_create_clientsession",
            create_session,
        ),
    ):
        yield


def fault_message(code: int, text: str) -> dict[str, Any]:
    """A push message of the account, as the feed lists it."""
    return {
        "title": text,
        "ctime": 1794441000,
        "params": {"body": {"event": "2.3", "value": [code]}},
    }

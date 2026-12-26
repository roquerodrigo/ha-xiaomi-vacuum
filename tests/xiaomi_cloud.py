"""The Xiaomi cloud as the integration sees it: only the HTTP requests are replaced."""

import base64
import hashlib
import json
from collections import Counter
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any
from unittest.mock import patch
from urllib.parse import urlsplit

import requests
from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4
from cryptography.hazmat.primitives.ciphers import Cipher
from requests.cookies import cookiejar_from_dict

if TYPE_CHECKING:
    from collections.abc import Generator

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


class FakeXiaomiCloud:
    """An account with one home, which counts every request by its purpose."""

    def __init__(self, *vacuums: FakeVacuum) -> None:
        self.vacuums = list(vacuums)
        self.ssecurity = SSECURITY
        self.service_token = SERVICE_TOKEN
        self.pass_token = PASS_TOKEN
        self.region = "de"
        self.map_blob: bytes | None = None
        #: The endpoint that knows the map; the other one answers without a URL.
        self.map_endpoint = "map_url_pro"
        self.messages: list[dict[str, Any]] = []
        self.requests: Counter[str] = Counter()
        self.actions: list[dict[str, Any]] = []
        #: What an endpoint answers instead: an exception, a status or a body.
        self.failures: dict[str, Exception | int | str] = {}
        self.sessions = 1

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
                response = _response(200, "ok", {"serviceToken": self.service_token})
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
            "userId": int(USER_ID),
            "passToken": self.pass_token,
            "location": "https://sts.api.io.mi.com/sts?d=wb&nonce=secret-nonce",
        }

    def _sign_in(self, cookies: dict[str, str]) -> requests.Response:
        accepted = cookies == {"userId": USER_ID, "passToken": self.pass_token}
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
        body = json.dumps(self._result(purpose, data, region)).encode()
        return _response(200, base64.b64encode(_rc4(key, body)).decode())

    def _result(self, purpose: str, data: Any, region: str) -> dict[str, Any]:
        if purpose == "homes":
            return {"code": 0, "result": {"homelist": [{"id": "7", "uid": USER_ID}]}}
        if purpose == "devices":
            listed = self.vacuums if region == self.region else []
            return {
                "code": 0,
                "result": {
                    "device_info": [
                        {
                            "did": f"did-{vacuum.model.rsplit('.', 1)[-1]}",
                            "name": vacuum.name,
                            "model": vacuum.model,
                            "token": "0" * 32,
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


@contextmanager
def online(cloud: FakeXiaomiCloud) -> Generator[None]:
    """Answer the HTTP requests of the integration with a fake cloud."""

    def request(self, method, url, **kwargs):
        return cloud.answer(url, **kwargs)

    with patch.object(requests.Session, "request", request):
        yield


def fault_message(code: int, text: str) -> dict[str, Any]:
    """A push message of the account, as the feed lists it."""
    return {
        "title": text,
        "ctime": 1794441000,
        "params": {"body": {"event": "2.3", "value": [code]}},
    }

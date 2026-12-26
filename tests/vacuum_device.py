"""A vacuum under the real library: only its UDP transport is replaced."""

import copy
import json
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from xiaomi_vacuum_sdk.miot.transport import MiotTransport

from tests.conftest import MODEL_FIXTURES

if TYPE_CHECKING:
    from collections.abc import Generator

_READS = frozenset({"miIO.info", "get_properties"})
CUSTOM_CLEANINGS = '{"user_labels": [{"id": 3, "name": "Afternoon cleaning"}]}'


class FakeVacuum:
    """Answers what a vacuum of the given model answers, and records the requests."""

    def __init__(self, model: str) -> None:
        fixture = copy.deepcopy(MODEL_FIXTURES[model])
        self.model = model
        self.mac: str = fixture["mac"]
        self.host: str = fixture["host"]
        self.name: str = fixture["name"]
        self.device_id = f"did-{model.rsplit('.', 1)[-1]}"
        self.firmware = "1.0.0"
        self.state: dict[str, Any] = {
            **fixture["state"],
            "config": CUSTOM_CLEANINGS,
        }
        self.replies: dict[str, Any] = fixture.get("replies", {})
        self.requests: list[tuple[str, Any]] = []
        #: Raised instead of answering, by method; ``None`` stands for every method.
        self.failures: dict[str | None, Exception] = {}
        #: Endpoints the library has open to this vacuum right now.
        self.open_endpoints: set[MiotTransport] = set()
        self.closed_endpoints = 0

    def answer(self, transport: MiotTransport, method: str, params: Any) -> Any:
        self.open_endpoints.add(transport)
        self.requests.append((method, copy.deepcopy(params)))
        failure = self.failures.get(method) or self.failures.get(None)
        if failure is not None:
            raise failure
        if method == "miIO.info":
            return {
                "model": self.model,
                "mac": self.mac,
                "fw_ver": self.firmware,
                "hw_ver": "rev1",
            }
        if method == "get_properties":
            return [
                {**request, "code": 0, "value": self.state.get(request["did"])}
                for request in params
            ]
        if method == "set_properties":
            return [{**request, "code": 0} for request in params]
        if method == "action":
            return {"code": 0}
        return self.replies.get(method, ["ok"])

    def raise_fault(self, code: int) -> None:
        """Report a fault, or none with 0, where the model reports it."""
        if "get_status" in self.replies:
            self.replies["get_status"][0]["error_code"] = code
        elif "fault_ids" in self.state:
            self.state["fault_ids"] = json.dumps({"ts": 1794441000, "fault": [code]})
        else:
            self.state["fault"] = code

    def polls(self) -> list[Any]:
        return [
            params for method, params in self.requests if method == "get_properties"
        ]

    def commands(self) -> list[tuple[str, Any]]:
        """Return the requests that ask the vacuum to do something."""
        return [
            (method, params)
            for method, params in self.requests
            if method not in _READS and method not in self.replies
        ]


@contextmanager
def connected(*vacuums: FakeVacuum) -> Generator[None]:
    """Put vacuums on the network; any other address does not answer."""
    from xiaomi_vacuum_sdk import MiotConnectionError

    def vacuum_at(transport: MiotTransport) -> FakeVacuum | None:
        return next((v for v in vacuums if v.host == transport._host), None)

    async def request(self, method, params):
        vacuum = vacuum_at(self)
        if vacuum is None:
            msg = f"Failed to execute handshake: no response from {self._host}"
            raise MiotConnectionError(msg)
        return vacuum.answer(self, method, params)

    async def close(self):
        vacuum = vacuum_at(self)
        if vacuum is not None and self in vacuum.open_endpoints:
            vacuum.open_endpoints.discard(self)
            vacuum.closed_endpoints += 1

    with (
        patch.object(MiotTransport, "request", request),
        patch.object(MiotTransport, "close", close),
    ):
        yield

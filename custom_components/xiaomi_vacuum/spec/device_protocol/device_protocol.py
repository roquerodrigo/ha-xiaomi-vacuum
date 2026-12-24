"""How a model's properties and actions travel to and from the device."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from xiaomi_vacuum_sdk import PropertyValue

    from ...data import JsonValue  # noqa: TID252
    from ..addresses import ActionBinding  # noqa: TID252
    from ..model_spec import ModelSpec  # noqa: TID252
    from ..property import Property  # noqa: TID252
    from .device_connection import DeviceConnection

type ActionStep = Callable[[], Awaitable[JsonValue]]
"""One device call of an action, started when the client awaits it."""


class DeviceProtocol(ABC):
    """
    Reads, writes and invokes a model's bindings over the local connection.

    The API client delegates every property and action of the spec to the
    model's protocol and keeps the error policy: it wraps each read and write,
    and runs each :data:`ActionStep` with its ack-timeout tolerance.
    """

    @abstractmethod
    async def async_read_state(
        self, connection: DeviceConnection, spec: ModelSpec
    ) -> dict[str, PropertyValue]:
        """Read every polled property, keyed by property name."""

    @abstractmethod
    async def async_read_properties(
        self, connection: DeviceConnection, spec: ModelSpec, names: Sequence[Property]
    ) -> dict[str, PropertyValue]:
        """Read the current value of the mapped properties among ``names``."""

    @abstractmethod
    async def async_write_property(
        self,
        connection: DeviceConnection,
        spec: ModelSpec,
        name: Property,
        *,
        value: bool | int,
    ) -> None:
        """Write one mapped property, encoded as its binding says."""

    @abstractmethod
    def action_steps(
        self, connection: DeviceConnection, action: ActionBinding
    ) -> list[ActionStep]:
        """Return the device calls that perform ``action``, in order."""

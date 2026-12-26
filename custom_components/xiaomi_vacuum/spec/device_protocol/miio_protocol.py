"""Properties and actions bound to named miIO commands (models before MIoT)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from xiaomi_vacuum_sdk import MiotError

from ...const import LOGGER  # noqa: TID252
from ..addresses import is_miio_action, is_miio_field  # noqa: TID252
from .device_protocol import ActionStep, DeviceProtocol
from .device_protocol_error import DeviceProtocolError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from xiaomi_vacuum_sdk import PropertyValue

    from ...data import JsonValue  # noqa: TID252
    from ..addresses import (  # noqa: TID252
        ActionBinding,
        MiioCommand,
        MiioFieldBinding,
        PropertyBinding,
    )
    from ..model_spec import ModelSpec  # noqa: TID252
    from ..property import Property  # noqa: TID252
    from .device_connection import DeviceConnection

_SECONDS_PER_HOUR = 3600
_PERCENT = 100


class MiioProtocol(DeviceProtocol):
    """
    Named miIO getters and commands, as models that predate MIoT take them.

    Every property is a :class:`~..addresses.MiioFieldBinding`: a read sends
    each getter once and reads every field bound to it, converted as the
    binding says. An action is a tuple of commands sent in order, each its own
    step. A property is written with its binding's ``setter`` command.
    """

    async def async_read_state(
        self, connection: DeviceConnection, spec: ModelSpec
    ) -> dict[str, PropertyValue]:
        """Send each polled getter once and read every field bound to it."""
        return await _read_fields(connection, _fields(spec.polled_properties))

    async def async_read_properties(
        self, connection: DeviceConnection, spec: ModelSpec, names: Sequence[Property]
    ) -> dict[str, PropertyValue]:
        """Read the mapped properties among ``names``."""
        fields = _fields(spec.property_mapping)
        return await _read_fields(
            connection, {name: fields[name] for name in names if name in fields}
        )

    async def async_write_property(
        self,
        connection: DeviceConnection,
        spec: ModelSpec,
        name: Property,
        *,
        value: bool | int,
    ) -> None:
        """Send the binding's ``setter`` command with the value as its parameter."""
        binding = spec.property_mapping.get(name)
        if binding is None or not is_miio_field(binding):
            msg = f"Unknown property: {name}"
            raise DeviceProtocolError(msg)
        setter = binding.get("setter")
        if setter is None:
            msg = f"Failed to set {name}: the model has no command to write it"
            raise DeviceProtocolError(msg)
        await connection.send(setter, [int(value)])

    def action_steps(
        self, connection: DeviceConnection, action: ActionBinding
    ) -> list[ActionStep]:
        """One step per command, in order."""
        if not is_miio_action(action):
            msg = "Failed to run action: a MIoT action on a miIO model"
            raise DeviceProtocolError(msg)
        return [_step(connection, command) for command in action]


def _step(connection: DeviceConnection, command: MiioCommand) -> ActionStep:
    return lambda: connection.send(command["method"], command.get("params", []))


def _fields(
    bindings: Mapping[Property, PropertyBinding],
) -> dict[str, MiioFieldBinding]:
    return {
        name: binding for name, binding in bindings.items() if is_miio_field(binding)
    }


async def _read_fields(
    connection: DeviceConnection, fields: dict[str, MiioFieldBinding]
) -> dict[str, PropertyValue]:
    replies: dict[str, JsonValue] = {}
    for binding in fields.values():
        if binding["method"] not in replies:
            replies[binding["method"]] = await _reply(connection, binding)
    return {
        name: _value(binding, replies[binding["method"]])
        for name, binding in fields.items()
    }


async def _reply(connection: DeviceConnection, binding: MiioFieldBinding) -> JsonValue:
    """Send one getter; an optional one that fails answers nothing."""
    try:
        return await connection.send(binding["method"])
    except MiotError as exception:
        if not binding.get("optional"):
            raise
        LOGGER.debug("Optional getter %s failed: %s", binding["method"], exception)
        return None


def _value(binding: MiioFieldBinding, reply: JsonValue) -> PropertyValue:
    """Read one field from a getter's reply, converted as its binding says."""
    value = _field(binding, reply)
    if not isinstance(value, int) or isinstance(value, bool):
        return value if isinstance(value, bool | float | str) else None
    lifetime = binding.get("lifetime")
    if lifetime:
        left = max(lifetime - value, 0)
        if binding.get("lifetime_unit") == "hours_left":
            return left // _SECONDS_PER_HOUR
        return round(left * _PERCENT / lifetime)
    divisor = binding.get("divisor")
    return value // divisor if divisor else value


def _field(binding: MiioFieldBinding, reply: JsonValue) -> JsonValue:
    """Locate a field in a reply: an object (or a one-object list), or a list."""
    if isinstance(reply, list) and "index" not in binding and len(reply) == 1:
        reply = reply[0]
    if isinstance(reply, dict):
        key = binding.get("key")
        return reply.get(key) if key is not None else None
    if isinstance(reply, list):
        index = binding.get("index")
        if index is not None and 0 <= index < len(reply):
            return reply[index]
    return None

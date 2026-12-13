"""Properties and actions addressed by MIoT ``siid``/``piid``/``aiid``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from xiaomi_vacuum_sdk import ActionAddress, PropertyAddress

from ..addresses import is_miio_action, is_miio_field  # noqa: TID252
from ..property import Property  # noqa: TID252
from .device_protocol import ActionStep, DeviceProtocol
from .device_protocol_error import DeviceProtocolError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from xiaomi_vacuum_sdk import PropertyValue

    from ..addresses import (  # noqa: TID252
        ActionBinding,
        MiotPropertyBinding,
        PropertyBinding,
    )
    from ..model_spec import ModelSpec  # noqa: TID252
    from .device_connection import DeviceConnection

# The vacuums silently drop any reply that does not fit in a single UDP
# datagram. The room list grows with the number and names of the rooms (non-ASCII
# names are escaped), so batching it with other properties can push the reply
# past that limit and leave every poll unanswered.
_STANDALONE_PROPERTIES = frozenset({Property.ROOM_INFORMATION})


class MiotProtocol(DeviceProtocol):
    """
    The MIoT ``get_properties`` / ``set_properties`` / ``action`` commands.

    The poll batches the polled properties into one request, except the
    standalone ones, each read alone. A masked property only owns some bits of
    the device value: reads expose them shifted down, writes keep the others.
    """

    async def async_read_state(
        self, connection: DeviceConnection, spec: ModelSpec
    ) -> dict[str, PropertyValue]:
        """Read every polled property, one request per group."""
        polled = _addresses(spec.polled_properties)
        values: dict[str, PropertyValue] = {}
        for properties in _group_property_requests(polled):
            values |= await connection.get_properties(properties)
        return _unmask(spec, values)

    async def async_read_properties(
        self, connection: DeviceConnection, spec: ModelSpec, names: Sequence[Property]
    ) -> dict[str, PropertyValue]:
        """Read the mapped properties among ``names`` in one request."""
        addresses = _addresses(spec.property_mapping)
        values = await connection.get_properties(
            {name: addresses[name] for name in names if name in addresses}
        )
        return _unmask(spec, values)

    async def async_write_property(
        self,
        connection: DeviceConnection,
        spec: ModelSpec,
        name: Property,
        *,
        value: bool | int,
    ) -> None:
        """
        Write one property, encoded as its binding says.

        A ``boolean`` property is written as a bool, any other as an integer. A
        masked property only owns some bits of the device value, so the current
        value is read first and the other bits are written back unchanged.
        """
        binding = _binding(spec, name)
        address = PropertyAddress(siid=binding["siid"], piid=binding["piid"])
        value = bool(value) if binding.get("boolean") else int(value)
        mask = binding.get("mask")
        if mask is not None:
            current = (await connection.get_properties({name: address})).get(name)
            if not isinstance(current, int) or isinstance(current, bool):
                msg = f"Failed to set {name}: could not read its current value"
                raise DeviceProtocolError(msg)
            value = (current & ~mask) | ((int(value) << _mask_shift(mask)) & mask)
        await connection.set_property(address, value)

    def action_steps(
        self, connection: DeviceConnection, action: ActionBinding
    ) -> list[ActionStep]:
        """One MIoT action call."""
        if is_miio_action(action):
            msg = "Failed to run action: a miIO command on a MIoT model"
            raise DeviceProtocolError(msg)
        address = ActionAddress(siid=action["siid"], aiid=action["aiid"])
        return [lambda: connection.call_action(address)]


def _binding(spec: ModelSpec, name: Property) -> MiotPropertyBinding:
    binding = spec.property_mapping.get(name)
    if binding is None:
        msg = f"Unknown property: {name}"
        raise DeviceProtocolError(msg)
    if is_miio_field(binding):
        msg = f"Failed to set {name}: a miIO binding on a MIoT model"
        raise DeviceProtocolError(msg)
    return binding


def _addresses(
    bindings: Mapping[Property, PropertyBinding],
) -> dict[str, PropertyAddress]:
    return {
        name: PropertyAddress(siid=binding["siid"], piid=binding["piid"])
        for name, binding in bindings.items()
        if not is_miio_field(binding)
    }


def _unmask(
    spec: ModelSpec, values: dict[str, PropertyValue]
) -> dict[str, PropertyValue]:
    """Keep only the bits a masked property owns, shifted down."""
    for name, mask in spec.property_masks.items():
        raw = values.get(name)
        if isinstance(raw, int) and not isinstance(raw, bool):
            values[name] = (raw & mask) >> _mask_shift(mask)
    return values


def _mask_shift(mask: int) -> int:
    """Bit position of the lowest set bit of ``mask``."""
    return (mask & -mask).bit_length() - 1


def _group_property_requests(
    properties: dict[str, PropertyAddress],
) -> list[dict[str, PropertyAddress]]:
    """Group the properties so each standalone one is read in its own request."""
    shared: dict[str, PropertyAddress] = {}
    standalone: list[dict[str, PropertyAddress]] = []
    for name, address in properties.items():
        if name in _STANDALONE_PROPERTIES:
            standalone.append({name: address})
        else:
            shared[name] = address
    return [shared, *standalone]

"""What a device protocol needs from the local connection."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from xiaomi_vacuum_sdk import ActionAddress, PropertyAddress, PropertyValue

    from ...data import JsonValue  # noqa: TID252


class DeviceConnection(Protocol):
    """The SDK client operations a :class:`DeviceProtocol` is built from."""

    async def get_properties(
        self, mapping: Mapping[str, PropertyAddress]
    ) -> dict[str, PropertyValue]:
        """Read MIoT properties, keyed by mapping name."""

    # Mirrors the SDK's MiotClient.set_property, which takes the value
    # positionally.
    async def set_property(
        self,
        address: PropertyAddress,
        value: bool | int | str,  # noqa: FBT001
    ) -> None:
        """Write one MIoT property."""

    async def call_action(
        self, address: ActionAddress, params: Sequence[JsonValue] | None = None
    ) -> JsonValue:
        """Invoke one MIoT action."""

    async def send(self, method: str, params: JsonValue | None = None) -> JsonValue:
        """Send one raw miIO command."""

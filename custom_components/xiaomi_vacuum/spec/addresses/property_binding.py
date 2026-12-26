"""How a property sits on the vacuum, whatever its protocol."""

from typing import TypeIs

from .miio_field_binding import MiioFieldBinding
from .miot_property_binding import MiotPropertyBinding

type PropertyBinding = MiotPropertyBinding | MiioFieldBinding
"""How one :class:`Property` sits on the device, whatever its protocol."""


def is_miio_field(binding: PropertyBinding) -> TypeIs[MiioFieldBinding]:
    """Whether the property is read with a miIO command instead of a MIoT address."""
    return "method" in binding

"""How an action reaches the vacuum, whatever its protocol."""

from typing import TypeIs

from .miio_command import MiioCommands
from .miot_action_address import MiotActionAddress

type ActionBinding = MiotActionAddress | MiioCommands
"""How one :class:`ModelActions` field reaches the device."""


def is_miio_action(binding: ActionBinding) -> TypeIs[MiioCommands]:
    """Whether the action is a sequence of miIO commands instead of a MIoT action."""
    return isinstance(binding, tuple)

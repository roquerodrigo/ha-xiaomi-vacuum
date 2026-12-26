"""Address of a MIoT action that takes an input."""

from .miot_action_address import MiotActionAddress


class MiotActionInputAddress(MiotActionAddress):
    """A :class:`MiotActionAddress` that also takes a property as its input."""

    in_piid: int

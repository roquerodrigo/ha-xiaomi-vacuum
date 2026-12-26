"""Device address shapes shared by the property and action mappings."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, NotRequired, TypedDict, TypeIs

if TYPE_CHECKING:
    from ..data import JsonValue  # noqa: TID252


class MiotPropertyAddress(TypedDict):
    """``{siid, piid}`` address of a MIoT property."""

    siid: int
    piid: int


class MiotPropertyBinding(MiotPropertyAddress, total=False):
    """
    How one :class:`Property` sits on the device: its address and encoding.

    ``mask`` makes the property own only those bits of a packed device value:
    reads expose the bits shifted down, writes keep every other bit as the
    device reports it (the X20+ cleaning mode in the low two bits of 4.23).
    ``boolean`` marks a property published as a real bool, written back as one
    instead of a ``0``/``1`` integer. ``polled`` set to False keeps a property
    out of the periodic poll, read only on demand.
    """

    mask: int
    boolean: bool
    polled: bool


class MiotEventAddress(TypedDict):
    """``{siid, eiid}`` address of a MIoT event."""

    siid: int
    eiid: int


class MiotActionAddress(TypedDict):
    """``{siid, aiid}`` address of a MIoT action."""

    siid: int
    aiid: int


class MiotActionInputAddress(MiotActionAddress):
    """A :class:`MiotActionAddress` that also takes a property as its input."""

    in_piid: int


class MiotSegmentCleanAddress(MiotActionAddress):
    """
    A Dreame ``start-clean`` action: work mode plus clean-extend data inputs.

    Room cleaning sends the segment work mode on ``mode_piid`` and the JSON
    room selection on ``data_piid`` in one call.
    """

    mode_piid: int
    data_piid: int


class MiioCommand(TypedDict):
    """
    One named miIO command of a model that predates MIoT (``app_start``, ...).

    ``params`` defaults to an empty list, what those devices expect for a
    command without arguments.
    """

    method: str
    params: NotRequired[list[JsonValue]]


type MiioCommands = tuple[MiioCommand, ...]
"""Commands sent in order to perform one action (e.g. pause, then go home)."""

type ActionBinding = MiotActionAddress | MiioCommands
"""How one :class:`ModelActions` field reaches the device."""


class MiioFieldBinding(TypedDict):
    """
    Where a model that predates MIoT publishes one :class:`Property`.

    ``method`` is the miIO getter whose reply carries the value. The reply is
    an object (or a one-object list) read at ``key``, or a list of values read
    at ``index``; with both, the reply's shape picks one. ``divisor`` turns
    the device unit into the integration's (mm² into m²), keeping whole
    numbers. ``lifetime`` is the seconds of use a consumable lasts: the value,
    seconds used, becomes the percentage or the hours left, per
    ``lifetime_unit``. ``setter`` names the command that writes the value,
    which takes it as its only parameter. ``polled`` set to False keeps the
    property out of the periodic poll. ``optional`` marks a getter whose
    failure leaves the property empty instead of failing the whole read.
    """

    method: str
    key: NotRequired[str]
    index: NotRequired[int]
    divisor: NotRequired[int]
    lifetime: NotRequired[int]
    lifetime_unit: NotRequired[Literal["percent_left", "hours_left"]]
    setter: NotRequired[str]
    polled: NotRequired[bool]
    optional: NotRequired[bool]


type PropertyBinding = MiotPropertyBinding | MiioFieldBinding
"""How one :class:`Property` sits on the device, whatever its protocol."""


def is_miio_field(binding: PropertyBinding) -> TypeIs[MiioFieldBinding]:
    """Whether the property is read with a miIO command instead of a MIoT address."""
    return "method" in binding


def is_miio_action(binding: ActionBinding) -> TypeIs[MiioCommands]:
    """Whether the action is a sequence of miIO commands instead of a MIoT action."""
    return isinstance(binding, tuple)

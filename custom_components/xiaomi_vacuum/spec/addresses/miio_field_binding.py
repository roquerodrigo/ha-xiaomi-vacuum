"""How a property sits on a vacuum that predates MIoT."""

from typing import TYPE_CHECKING, Literal, NotRequired, TypedDict

if TYPE_CHECKING:
    from .miio_param_source import MiioParamSource


class MiioFieldBinding(TypedDict):
    """
    Where a model that predates MIoT publishes one :class:`Property`.

    ``method`` is the miIO getter whose reply carries the value. The reply is
    an object (or a one-object list) read at ``key``, or a list of values read
    at ``index``; with both, the reply's shape picks one. ``divisor`` turns the
    device unit into the integration's (mm² into m²), keeping whole numbers
    unless ``decimals`` says how many to keep. ``lifetime`` is the seconds of
    use a consumable lasts: the value, seconds used, becomes the percentage or
    the hours left, per ``lifetime_unit``. ``setter`` names the command that
    writes the value, which takes it as its only parameter. ``polled`` set to
    False keeps the property out of the periodic poll. ``optional`` marks a
    getter whose failure leaves the property empty instead of failing the whole
    read. ``params_from`` says where the parameter of the getter comes from.
    """

    method: str
    key: NotRequired[str]
    index: NotRequired[int]
    divisor: NotRequired[int]
    decimals: NotRequired[int]
    lifetime: NotRequired[int]
    lifetime_unit: NotRequired[Literal["percent_left", "hours_left"]]
    setter: NotRequired[str]
    polled: NotRequired[bool]
    optional: NotRequired[bool]
    params_from: NotRequired[MiioParamSource]

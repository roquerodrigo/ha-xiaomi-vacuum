"""A named command of a vacuum that predates MIoT."""

from typing import TYPE_CHECKING, NotRequired, TypedDict

if TYPE_CHECKING:
    from ...models import JsonValue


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

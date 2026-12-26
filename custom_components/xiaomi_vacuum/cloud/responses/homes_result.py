"""The homes of the account."""

from typing import TYPE_CHECKING, NotRequired, TypedDict

if TYPE_CHECKING:
    from .home_entry import HomeEntry


class HomesResult(TypedDict):
    """``gethome`` result: the homes the account owns and the shared ones."""

    homelist: NotRequired[list[HomeEntry] | None]
    share_home_list: NotRequired[list[HomeEntry] | None]

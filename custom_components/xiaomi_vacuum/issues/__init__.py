"""Issues xiaomi_vacuum shows among the repairs."""

from .cannot_connect import (
    async_create_cannot_connect_issue,
    async_delete_cannot_connect_issue,
)
from .unsupported_model import (
    async_create_unsupported_model_issue,
    async_delete_unsupported_model_issue,
)
from .vacuum_not_in_account import (
    async_create_vacuum_not_in_account_issue,
    async_delete_vacuum_not_in_account_issue,
)
from .vacuum_paired_again import (
    async_create_vacuum_paired_again_issue,
    async_delete_vacuum_paired_again_issue,
)

__all__ = [
    "async_create_cannot_connect_issue",
    "async_create_unsupported_model_issue",
    "async_create_vacuum_not_in_account_issue",
    "async_create_vacuum_paired_again_issue",
    "async_delete_cannot_connect_issue",
    "async_delete_unsupported_model_issue",
    "async_delete_vacuum_not_in_account_issue",
    "async_delete_vacuum_paired_again_issue",
]

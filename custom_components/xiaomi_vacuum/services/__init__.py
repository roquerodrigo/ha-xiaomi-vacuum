"""Actions of xiaomi_vacuum, all of them on the vacuum entity."""

from .clean_zone import async_register_clean_zone, parse_cleaning_zone
from .refresh_fault_history import async_register_refresh_fault_history
from .remote_control import async_register_remote_control
from .start_custom_cleaning import (
    async_offer_custom_cleanings,
    async_register_start_custom_cleaning,
)

__all__ = [
    "async_offer_custom_cleanings",
    "async_register_clean_zone",
    "async_register_refresh_fault_history",
    "async_register_remote_control",
    "async_register_start_custom_cleaning",
    "parse_cleaning_zone",
]

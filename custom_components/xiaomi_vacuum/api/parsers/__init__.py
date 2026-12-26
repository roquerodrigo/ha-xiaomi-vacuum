"""Turn what the vacuum answers into models."""

from .custom_cleaning_parser import parse_custom_cleanings
from .device_info_parser import parse_device_info
from .state_parser import parse_state

__all__ = ["parse_custom_cleanings", "parse_device_info", "parse_state"]

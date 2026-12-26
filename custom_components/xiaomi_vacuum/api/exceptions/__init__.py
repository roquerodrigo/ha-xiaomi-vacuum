"""Errors of the local client."""

from .api_client_communication_error import XiaomiVacuumApiClientCommunicationError
from .api_client_error import XiaomiVacuumApiClientError

__all__ = ["XiaomiVacuumApiClientCommunicationError", "XiaomiVacuumApiClientError"]

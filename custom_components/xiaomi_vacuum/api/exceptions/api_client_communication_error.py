"""Error of a vacuum that does not answer."""

from .api_client_error import XiaomiVacuumApiClientError


class XiaomiVacuumApiClientCommunicationError(XiaomiVacuumApiClientError):
    """The vacuum did not answer: offline, out of the network or a wrong token."""

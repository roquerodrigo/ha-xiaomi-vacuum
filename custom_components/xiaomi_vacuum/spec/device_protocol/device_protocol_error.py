"""Error raised when a protocol cannot carry out a request."""


class DeviceProtocolError(Exception):
    """A request the model's bindings cannot express (no setter, wrong kind)."""

"""Error raised when a protocol cannot carry out a request."""

from __future__ import annotations


class DeviceProtocolError(Exception):
    """A request the model's bindings cannot express (no setter, wrong kind)."""

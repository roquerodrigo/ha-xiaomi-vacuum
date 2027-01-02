"""Error raised when a clean of rooms or zones cannot be started."""


class RoomCleaningError(Exception):
    """The requested rooms or zones cannot be cleaned with what the device reports."""

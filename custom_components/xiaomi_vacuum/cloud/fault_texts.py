"""The texts of the faults, and when to look for the ones that are missing."""

# Seconds to wait after each attempt; the last pause repeats.
_PAUSES = (60, 600, 3600)
# Reads of the feed without a message for a code, before it is given up.
_MOST_MISSES = 3


class FaultTexts:
    """
    What the account told about each fault code.

    A message may arrive some time after its fault, so a code without one is looked
    for a few times and then no more: some never have a message. A feed that could
    not be read proves nothing about the code.
    """

    def __init__(self) -> None:
        """Start without a text."""
        self._texts: dict[int, str] = {}
        self._misses: dict[int, int] = {}
        self._failures = 0
        self._next_at: dict[int, float] = {}

    def get(self, code: int) -> str | None:
        """Return the text of a code, if it is known."""
        return self._texts.get(code)

    def is_due(self, code: int, now: float) -> bool:
        """Return whether the feed is worth reading for a code at this time."""
        return (
            code != 0
            and code not in self._texts
            and self._misses.get(code, 0) < _MOST_MISSES
            and now >= self._next_at.get(code, 0)
        )

    def add(self, code: int, texts: dict[int, str], now: float) -> None:
        """Keep the texts of a feed that was read for a code."""
        self._failures = 0
        self._texts.update(texts)
        self._misses[code] = self._misses.get(code, 0) + 1
        self._wait(code, self._misses[code], now)

    def fail(self, code: int, now: float) -> None:
        """Wait after a feed that could not be read for a code."""
        self._failures += 1
        self._wait(code, self._failures, now)

    def _wait(self, code: int, attempts: int, now: float) -> None:
        self._next_at[code] = now + _PAUSES[min(attempts, len(_PAUSES)) - 1]

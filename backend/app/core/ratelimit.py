import time
from collections import deque

from app.core.config import settings


class SlidingWindowLimiter:
    """In-memory per-key limiter (fine for a single API process)."""

    max_keys = 10_000

    def __init__(self, limit: int, window_seconds: float = 60.0) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        """Counts one attempt. Returns False (without counting) when the limit is reached."""
        now = time.monotonic()
        if key not in self._hits and len(self._hits) >= self.max_keys:
            self._prune(now)
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] > self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True

    def undo(self, key: str) -> None:
        """Takes back the latest attempt."""
        if self._hits.get(key):
            self._hits[key].pop()

    def forget(self, key: str) -> None:
        self._hits.pop(key, None)

    def reset(self) -> None:
        self._hits.clear()

    def _prune(self, now: float) -> None:
        """Drops idle keys so made-up emails cannot fill the memory."""
        self._hits = {k: h for k, h in self._hits.items() if h and now - h[-1] <= self.window}


# Attempts are counted before the password is checked, so parallel guesses cannot slip through.
login_by_account = SlidingWindowLimiter(settings.login_max_failures, 15 * 60)
login_by_address = SlidingWindowLimiter(settings.login_max_failures_per_address, 15 * 60)
registrations = SlidingWindowLimiter(settings.registrations_per_hour, 60 * 60)

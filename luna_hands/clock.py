"""Monotonic session clock for Luna Hands runs."""

from __future__ import annotations

import time


class MonotonicClock:
    """Tracks elapsed monotonic seconds since session start."""

    def __init__(self) -> None:
        self._started = time.monotonic()

    def now(self) -> float:
        return time.monotonic()

    def elapsed(self) -> float:
        return max(0.0, time.monotonic() - self._started)

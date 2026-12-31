"""Bounded failure-streak tracking for iterative verification loops."""

from collections.abc import Sequence


def advance_failure_count(current_streak: int, outcomes: Sequence[bool]) -> int:
    """Update consecutive failure count from a sequence of step outcomes.

    Each False increments the streak; any True resets the streak to zero.
    """
    streak = max(0, int(current_streak))
    for passed in outcomes:
        if passed:
            streak = 0
        else:
            streak += 1
    return streak

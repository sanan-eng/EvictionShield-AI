"""Shared counting primitive, independent of legal rule approval."""

from collections.abc import Callable
from datetime import date, timedelta

from rules.exceptions import RuleError


def advance_counted_days(start: date, count: int, is_countable: Callable[[date], bool]) -> date:
    """Advance past start, counting only days accepted by the supplied calendar."""
    if count < 0:
        raise RuleError("Cannot count a negative period.")
    for _ in range(10000):
        if count == 0:
            return start
        start += timedelta(days=1)
        if is_countable(start):
            count -= 1
    raise RuleError("Calendar has no usable counting range.")

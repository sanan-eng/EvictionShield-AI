"""Explicit state holiday calendars with court-specific overrides."""

from datetime import date
from typing import Literal

from rules.exceptions import UnverifiedRuleError
from rules.schema import Rule

Mode = Literal["calendar_days", "court_days", "business_days"]


def is_open(day: date, rule: Rule, mode: Mode) -> bool:
    """Return whether a day counts, with judicial overrides taking precedence."""
    if rule.holiday_calendar == "reviewed_dates":
        review = rule.review
        if review is None or not review.valid_from <= day <= review.valid_through:
            raise UnverifiedRuleError("Date outside reviewed calendar coverage.")
        if mode == "calendar_days":
            return True
        if (
            isinstance(rule.weekend_days, str)
            or isinstance(rule.judicial_open, str)
            or isinstance(rule.judicial_closed, str)
        ):
            raise UnverifiedRuleError("Unverified calendar configuration.")
        if day in rule.judicial_open:
            return True
        if day in rule.judicial_closed:
            return False
        return day.weekday() not in rule.weekend_days
    if mode == "calendar_days":
        return True
    try:
        import holidays
    except ImportError as exc:
        raise RuntimeError("Install holidays using python tasks.py install") from exc
    if (
        isinstance(rule.weekend_days, str)
        or isinstance(rule.judicial_open, str)
        or isinstance(rule.judicial_closed, str)
    ):
        raise ValueError("Unverified calendar configuration")

    if mode == "court_days":
        if day in rule.judicial_open:
            return True
        if day in rule.judicial_closed:
            return False
    return day.weekday() not in rule.weekend_days and day not in holidays.US(
        subdiv=rule.state, years=day.year
    )

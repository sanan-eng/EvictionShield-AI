"""Validated rule configuration; placeholders are never executable."""

from datetime import date
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, model_validator

from core.state import Model, NoticeType

Pending = Literal["TODO_VERIFY"]
Delivery = Literal["personal", "substituted", "post_and_mail", "mail"]


class Adjustment(Model):
    """Extra days counted using the explicitly configured counting mode."""

    add_days: int = Field(ge=0, le=366)
    day_count: Literal["calendar_days", "court_days", "business_days"]


def _https_url(value: str) -> bool:
    parsed = urlsplit(value)
    return (
        parsed.scheme == "https"
        and bool(parsed.hostname)
        and parsed.username is None
        and parsed.password is None
    )


class ApprovedLocation(Model):
    """Explicit local scope, not an assertion that all local rules are covered."""

    county: str = Field(min_length=1)
    city: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_names(self) -> "ApprovedLocation":
        if not self.county.strip() or not self.city.strip():
            raise ValueError("County and city must be specified")
        return self


class ReviewDetails(Model):
    """Review provenance and bounded coverage for an executable rule."""

    source_section: str = Field(min_length=1)
    source_retrieved_date: date
    calendar_source_url: str
    calendar_source_section: str = Field(min_length=1)
    calendar_retrieved_date: date
    valid_from: date
    valid_through: date
    locations: list[ApprovedLocation] = Field(min_length=1)

    @model_validator(mode="after")
    def check_details(self) -> "ReviewDetails":
        if not self.source_section.strip() or not self.calendar_source_section.strip():
            raise ValueError("Source sections must be specified")
        if not _https_url(self.calendar_source_url):
            raise ValueError("Calendar source must use HTTPS")
        if self.valid_from > self.valid_through:
            raise ValueError("Invalid review coverage interval")
        return self


class Rule(Model):
    """Data-driven deadline rule; verification is separate from schema validity."""

    rule_id: str
    state: str = Field(pattern=r"^[A-Z]{2}$")
    notice_type: NoticeType
    period_days: int | Pending
    day_count: Literal["calendar_days", "court_days", "business_days", "TODO_VERIFY"]
    start_counting: Literal["day_after_service", "day_of_service", "TODO_VERIFY"]
    delivery_adjustments: dict[Delivery, Adjustment | Pending] | Pending
    source_url: str
    effective_date: date | Pending
    holiday_calendar: Literal["state_us", "reviewed_dates", "TODO_VERIFY"]
    weekend_days: list[int] | Pending
    rollover: Literal["none", "next_open_day", "TODO_VERIFY"]
    judicial_closed: list[date] | Pending
    judicial_open: list[date] | Pending
    reviewed_by: str | None = None
    reviewed_on: date | None = None
    review: ReviewDetails | None = None
    review_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    test_only: bool = False
    default_delivery: Delivery | None = None

    @model_validator(mode="after")
    def validate_values(self) -> "Rule":
        """Reject invalid numeric and calendar configuration at load time."""
        if isinstance(self.period_days, int) and not 1 <= self.period_days <= 3660:
            raise ValueError("period_days must be between 1 and 3660")
        if isinstance(self.weekend_days, list) and (
            any(day not in range(7) for day in self.weekend_days)
            or len(set(self.weekend_days)) == 7
        ):
            raise ValueError("Invalid weekend_days")
        if isinstance(self.judicial_open, list) and isinstance(self.judicial_closed, list):
            if set(self.judicial_open) & set(self.judicial_closed):
                raise ValueError("Conflicting judicial overrides")
        if self.source_url != "TODO_VERIFY" and not _https_url(self.source_url):
            raise ValueError("source_url must be HTTPS")
        return self

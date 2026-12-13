"""Official-source snapshots for bounded counting; not a legal applicability decision."""

from datetime import date
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import yaml
from pydantic import Field, field_validator, model_validator

from core.state import Model, NoticeType, ReviewAnswer
from rules.arithmetic import advance_counted_days
from rules.exceptions import RuleError
from rules.schema import ApprovedLocation

ROOT = Path(__file__).resolve().parent / "research"
WARNING = (
    "FICTIONAL SOURCE-BASED ARITHMETIC — not an individual legal deadline. "
    "Legal review pending. Verify with qualified legal assistance."
)


class Source(Model):
    """Original source location and research access status."""

    url: str
    section: str = Field(min_length=1)
    retrieved: date
    access: Literal["indexed_official", "full_official"]

    @field_validator("url")
    @classmethod
    def official_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        host = parsed.hostname or ""
        if (
            parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or parsed.port not in (None, 443)
            or not host.endswith(".gov")
        ):
            raise ValueError("Expected an official HTTPS government source")
        return value


class ResearchRule(Model):
    """Research snapshot for bounded conditional and fictional counting."""

    state: str = Field(pattern=r"^[A-Z]{2}$")
    notice_type: NoticeType
    title: str
    period_days: int = Field(ge=1, le=366)
    day_count: Literal["court_days", "calendar_days"]
    start_counting: Literal["day_after_service"]
    delivery_method: Literal["personal"]
    scope: str
    summary: str
    calendar_from: date
    calendar_through: date
    closed_days: list[date]
    weekend_days: list[int]
    end_closed_policy: Literal["count_open_days", "refuse"]
    calendar_scope: str
    sources: list[Source] = Field(min_length=1)
    pending: list[str] = Field(min_length=1)
    examples: dict[str, date] = Field(min_length=1)
    estimate_locations: list[ApprovedLocation] = Field(default_factory=list)
    estimate_required_answers: dict[str, ReviewAnswer] = Field(default_factory=dict)

    @model_validator(mode="after")
    def valid_scope(self) -> "ResearchRule":
        """Reject inconsistent calendars and demonstration policies."""
        if self.calendar_from > self.calendar_through:
            raise ValueError("Invalid calendar bounds")
        if any(
            not self.calendar_from <= day <= self.calendar_through
            for day in [*self.closed_days, *self.examples.values()]
        ):
            raise ValueError("Date outside example calendar")
        if sorted(self.weekend_days) != [5, 6]:
            raise ValueError("Expected Saturday and Sunday")
        if (self.day_count == "court_days") != (self.end_closed_policy == "count_open_days"):
            raise ValueError("Inconsistent counting policy")
        if self.notice_type in ("unknown", "petition_summons"):
            raise ValueError("Unsupported demonstration notice")
        if self.estimate_locations and (
            not self.estimate_required_answers
            or "unsure" in self.estimate_required_answers.values()
        ):
            raise ValueError("Conditional counting requires explicit notice-specific checks")
        return self


class Illustration(Model):
    """Distinct from DeadlineResult: cannot represent a case deadline."""

    example: str
    fictional_service_date: date
    illustration_date: date | None = None
    calculation_steps: list[str] = Field(default_factory=list)
    refusal: str | None = None

    @property
    def warning(self) -> str:
        """This label is not a caller-configurable model field."""
        return WARNING


def load_research(state: str, notice_type: str | None = None) -> ResearchRule | None:
    """Read research data without reading case details or calling a provider."""
    if len(state) != 2 or not state.isascii() or not state.isalpha():
        return None
    path = ROOT / f"{state.lower()}.yaml"
    if notice_type is not None:
        if not notice_type.isascii() or not notice_type.replace("_", "").isalpha():
            return None
        specific = ROOT / state.lower() / f"{notice_type}.yaml"
        if specific.is_file():
            path = specific
    if not path.is_file():
        return None
    rule = ResearchRule.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    if rule.state != state.upper():
        raise RuleError("Research state mismatch.")
    return rule if notice_type is None or rule.notice_type == notice_type else None


def count_from_service(rule: ResearchRule, service: date) -> tuple[date, list[str]]:
    """Count under the published schedule only; not an applicability decision."""
    if not rule.calendar_from <= service <= rule.calendar_through:
        raise RuleError("Service date is outside the bounded source calendar.")
    steps: list[str] = [f"{service.isoformat()}: service date; not counted."]
    counted = 0

    def closed(day: date) -> bool:
        return day.weekday() in rule.weekend_days or day in rule.closed_days

    def count_day(day: date) -> bool:
        nonlocal counted
        if not rule.calendar_from <= day <= rule.calendar_through:
            raise RuleError("Calculation crosses the bounded source calendar.")
        if rule.day_count == "court_days" and closed(day):
            steps.append(f"{day.isoformat()}: skipped (weekend or listed court holiday).")
            return False
        counted += 1
        steps.append(f"{day.isoformat()}: counted day {counted}.")
        return True

    end = advance_counted_days(service, rule.period_days, count_day)
    if rule.end_closed_policy == "refuse" and closed(end):
        raise RuleError(
            "Last calendar day is a weekend or listed public holiday; "
            "rent-demand rollover has not been established."
        )
    return end, steps


def illustrate(rule: ResearchRule, example: str) -> Illustration:
    """Run only an authored fictional example; no document data accepted."""
    if example not in rule.examples:
        raise RuleError("Select a predefined fictional example.")
    service = rule.examples[example]
    try:
        end, steps = count_from_service(rule, service)
    except RuleError as exc:
        return Illustration(example=example, fictional_service_date=service, refusal=str(exc))
    steps[0] = f"{service.isoformat()}: fictional personal service; not counted."
    return Illustration(
        example=example,
        fictional_service_date=service,
        illustration_date=end,
        calculation_steps=steps,
    )

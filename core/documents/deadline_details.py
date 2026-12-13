"""Extract literal notice timing facts locally; never establish a legal deadline."""

import re
from datetime import date
from typing import Literal, cast

from core.documents.validate_fields import labeled_values, parse_literal_date
from core.safety.injection import strip_instructions
from core.state import DeadlineInputs

DayUnit = Literal["calendar_days", "court_days", "business_days"]
Period = tuple[int, DayUnit | None]

_DATE_LABELS = (
    "requested payment date",
    "payment due date",
    "requested deadline",
    "payment deadline",
    "date printed as deadline",
    "printed deadline",
    "notice deadline",
    "response deadline",
    "deadline",
    "pay by",
    "pay or quit by",
    "cure deadline",
    "compliance deadline",
    "date to vacate",
    "vacate by",
    "move out by",
)
_PERIOD_LABELS = (
    "notice period",
    "number of days",
    "number of days written on the notice",
    "days to respond",
    "days to comply",
    "days to pay",
    "days to cure",
    "days to vacate",
    "notice period (days)",
)
_MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|"
    r"Nov(?:ember)?|Dec(?:ember)?)\.?"
)
_DATE = (
    rf"(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}/\d{{1,2}}/\d{{4}}|"
    rf"{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}})"
)
# Only action-specific due dates, not a date mentioned anywhere in the document.
_DIRECTIVE = r"(?:^\s*|\b(?:you|tenant)\s+(?:must|shall|are\s+required\s+to)\s+)"
_ACTION = (
    r"(?:pay(?:\s+(?:the\s+)?(?:outstanding\s+)?(?:rent|balance|amount(?:\s+due)?))?|"
    r"vacate(?:\s+(?:the\s+)?(?:premises|property))?|move\s+out|cure|comply|respond)"
)
_ACTION_DATE = re.compile(
    rf"(?:{_DIRECTIVE}{_ACTION}\s+|^\s*payment\s+(?:must\s+be\s+received\s+)?)"
    rf"(?:(?:is\s+)?due(?:\s+by|\s+on)?\s+|no\s+later\s+than\s+|"
    rf"on\s+or\s+before\s+|by\s+)"
    rf"(?P<date>{_DATE})(?![\w/\-])",
    re.I,
)

_WORD_NUMBERS = {
    name: i
    for i, name in enumerate(
        (
            "zero one two three four five six seven eight nine ten eleven twelve "
            "thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
        ).split()
    )
}
_TENS = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
_WORD = (
    rf"(?:{'|'.join(_WORD_NUMBERS)}|"
    rf"(?:{'|'.join(_TENS)})(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?)"
)
_NUMBER = rf"(?:\d{{1,4}}|{_WORD})"
_COUNT = rf"(?P<count>{_NUMBER})(?:\s*\(\s*(?P<alternate>{_NUMBER})\s*\))?"
_DAY_PART = r"(?:(?:\s+|-)(?P<unit>calendar|court|business))?[ -]+days?"
_PERIOD = re.compile(rf"^{_COUNT}(?:{_DAY_PART})?$", re.I)
_TITLE = re.compile(
    rf"^\s*(?:#\s*|[*_]+\s*)?(?:notice\s*[-:]\s*)?"
    rf"{_COUNT}{_DAY_PART}\s+(?:notice|rent\s+demand)\b"
    r"(?=\s+(?:to|for|of|demand|termination)\b|\s*[:*_.-]|\s*$)",
    re.I,
)
_ACTION_PERIOD = re.compile(
    rf"{_DIRECTIVE}{_ACTION}\s+within\s+{_COUNT}{_DAY_PART}\b",
    re.I,
)
_HAVE_PERIOD = re.compile(
    rf"\b(?:you|tenant)\s+(?:have|has|are\s+given)\s+{_COUNT}{_DAY_PART}"
    rf"\s+to\s+{_ACTION}\b",
    re.I,
)
# Do not silently choose the first of alternatives or recurring rental periods.
_RECURRING_OR_ALTERNATIVE = re.compile(
    r"\b(?:each|every)\s+month\b|\b(?:or|to)\s+"
    rf"{_NUMBER}\s+(?:(?:calendar|court|business)\s+)?days?\b",
    re.I,
)


def _number(value: str) -> int | None:
    if value.isascii() and value.isdigit():
        number = int(value)
    else:
        words = value.casefold().replace("-", " ").split()
        if len(words) == 1:
            number = _WORD_NUMBERS.get(words[0], _TENS.get(words[0], 0))
        elif len(words) == 2 and words[0] in _TENS and words[1] in _WORD_NUMBERS:
            number = _TENS[words[0]] + _WORD_NUMBERS[words[1]]
        else:
            return None
    return number if 1 <= number <= 3660 else None


def _period(match: re.Match[str] | None) -> Period | None:
    if match is None:
        return None
    count = _number(match.group("count"))
    alternate = match.group("alternate")
    if count is None or (alternate is not None and _number(alternate) != count):
        return None
    raw_unit = match.group("unit")
    unit = cast(DayUnit, raw_unit.lower() + "_days") if raw_unit else None
    return count, unit


def _unique_period(values: list[Period | None]) -> Period | None:
    if not values or any(value is None for value in values):
        return None
    parsed = [value for value in values if value is not None]
    counts = {value[0] for value in parsed}
    units = {value[1] for value in parsed if value[1] is not None}
    if len(counts) != 1 or len(units) > 1:
        return None
    return parsed[0][0], next(iter(units), None)


def _unique_date(values: list[date | None]) -> date | None:
    if not values or any(value is None for value in values):
        return None
    return values[0] if len(set(values)) == 1 else None


def _label_values(text: str, labels: tuple[str, ...]) -> list[str]:
    """Accept an adjacent nonblank line after an otherwise empty explicit label."""
    lines = text.splitlines()
    values: list[str] = []
    for i, line in enumerate(lines):
        for value in labeled_values(line, labels):
            if not value and i + 1 < len(lines):
                value = lines[i + 1].strip()
            values.append(value)
    return values


def extract_deadline_inputs(text: str) -> DeadlineInputs:
    """Recognize explicit labels and narrowly scoped deadline language.

    Unparseable, missing or conflicting values remain unset. A number in a
    monthly rent clause, appointment date or unrelated event is not a deadline.
    The result never carries applicability approval or inferred day counts.
    """
    clean = strip_instructions(text)
    dates = [parse_literal_date(value) for value in _label_values(clean, _DATE_LABELS)]
    periods = [
        _period(_PERIOD.fullmatch(value.strip().removesuffix("\\").strip().removesuffix(".")))
        for value in _label_values(clean, _PERIOD_LABELS)
    ]
    for line in clean.splitlines():
        # Removing emphasis helps copied headings and prose, but preserves the
        # dates themselves. Unlabeled prose must match an explicit action phrase.
        plain = line.replace("**", "").replace("__", "").replace("\u00a0", " ")
        date_matches = list(_ACTION_DATE.finditer(plain))
        if date_matches:
            # Multiple distinct dates on a prose line may be alternatives, not
            # a unique deadline. Explicit separate labels still work.
            mentioned = {parse_literal_date(m.group()) for m in re.finditer(_DATE, plain, re.I)}
            if len(mentioned) > 1 or None in mentioned:
                dates.append(None)
            else:
                dates.extend(parse_literal_date(m.group("date")) for m in date_matches)
        title = _TITLE.match(plain)
        if title:
            periods.append(_period(title))
        prose = [*_ACTION_PERIOD.finditer(plain), *_HAVE_PERIOD.finditer(plain)]
        if prose and _RECURRING_OR_ALTERNATIVE.search(plain):
            periods.append(None)
        else:
            periods.extend(_period(match) for match in prose)
    period = _unique_period(periods)
    return DeadlineInputs(
        printed_deadline=_unique_date(dates),
        printed_period_days=period[0] if period is not None else None,
        printed_period_unit=period[1] if period is not None else None,
    )


def calendar_day_gap(service_date: date | None, printed_deadline: date | None) -> int | None:
    """Elapsed calendar days between two literal dates; not a statutory period.

    No inclusive counting, holiday adjustment, delivery extension or assumptions.
    Negative intervals are unresolved, not converted into an unsigned count.
    """
    if service_date is None or printed_deadline is None or printed_deadline < service_date:
        return None
    return (printed_deadline - service_date).days

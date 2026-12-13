"""Conservative local extraction and evidence checks for explicitly labeled facts.

No fixture filenames or ground truth are used. The same validator runs on real
and synthetic notices. Dates are copied as facts, never calculated as deadlines.
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from core.state import NoticeFacts

_LABELS: dict[str, tuple[str, ...]] = {
    "notice_type": ("notice type", "type"),
    "issue_date": ("issue date", "date issued", "date of notice", "notice dated"),
    "service_date": ("service date", "date served", "date of service", "served on"),
    "delivery_method": ("delivery method", "delivery", "method of service", "service method"),
    "amount_claimed": ("amount claimed", "amount demanded", "amount due", "amount"),
    "tenant_name": ("tenant name", "tenant"),
    "landlord_name": ("landlord name", "landlord"),
    "property_address": ("property address", "rental address", "premises address"),
    "stated_reason": ("stated reason", "reason for notice", "reason"),
}
_TYPES = {
    "pay_or_quit",
    "cure_or_quit",
    "no_fault_termination",
    "rent_demand",
    "petition_summons",
    "unknown",
}
_DELIVERIES = {"personal", "substituted", "post_and_mail", "mail", "unknown"}
_UNCERTAIN = {"", "unknown", "n/a", "none", "not stated", "not provided", "null", "[blank]"}
_MAX_TEXT = 1_000
_LABEL_CONFIDENCE = 0.95  # Heuristic evidence strength; not calibrated probability.
_MODEL_CAP = 0.79  # A model-only value must be reviewed.


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


def _meaningful(text: str) -> bool:
    return bool(
        len(text) <= _MAX_TEXT
        and _norm(text) not in _UNCERTAIN
        and "[pii_" not in text.casefold()
        and "[removed suspected instruction]" not in text.casefold()
    )


def _unwrap(value: str) -> str:
    """Remove only a paired Markdown emphasis wrapper around an entire value."""
    value = value.strip()
    for marker in ("**", "__", "*", "_"):
        if value.startswith(marker) and value.endswith(marker) and len(value) > 2 * len(marker):
            return value[len(marker) : -len(marker)].strip()
    return value


def labeled_values(text: str, names: tuple[str, ...]) -> list[str]:
    """Read explicit single-line labels in plain text or copied Markdown.

    Match label emphasis on either side of the colon, e.g. **Issue Date:**
    or **Issue Date**:, without treating headings, prose or table totals as
    claimed fields. Retain blanks and conflicts so downstream checks refuse.
    """
    labels = "|".join(re.escape(name) for name in names)
    label = rf"(?:{labels})"
    patterns = (
        re.compile(
            rf"^(?P<mark>\*\*|__|\*|_){label}[ \t]*:[ \t]*(?P=mark)[ \t]*(?P<value>.*)$", re.I
        ),
        re.compile(
            rf"^(?P<mark>\*\*|__|\*|_){label}[ \t]*(?P=mark)[ \t]*:[ \t]*(?P<value>.*)$", re.I
        ),
        re.compile(rf"^{label}[ \t]*:[ \t]*(?P<value>.*)$", re.I),
    )
    values: list[str] = []
    for line in text.splitlines():
        # Normalize nonbreaking spaces often introduced by rich text / PDF copying.
        line = line.replace("\u00a0", " ").replace("\u202f", " ").strip()
        line = re.sub(r"^[-+*][ \t]+", "", line, count=1)
        # Whole-line bold is a supported alternative to a bold label.
        for candidate in dict.fromkeys((line, _unwrap(line))):
            match = next((m for pattern in patterns if (m := pattern.fullmatch(candidate))), None)
            if match is not None:
                values.append(_unwrap(match.group("value")))
                break
    return values


def private_label_values(text: str) -> dict[str, str]:
    """Find explicit names and addresses for the local redaction map."""
    values = labeled_values(
        text,
        (
            "tenant name",
            "tenant",
            "landlord name",
            "landlord",
            "property address",
            "rental address",
            "premises address",
            "address",
        ),
    )
    return {str(i): value for i, value in enumerate(values) if _meaningful(value)}


def parse_literal_date(value: str) -> date | None:
    """Accept ISO, explicit month-name dates and unambiguous US numeric dates."""
    value = " ".join(value.strip().removesuffix("\\").strip().removesuffix(".").split())
    value = re.sub(r"(\b[A-Za-z]{3})\. (?=\d)", r"\1 ", value)
    value = re.sub(r"(\b\d{1,2})(?:st|nd|rd|th)(?=,? )", r"\1", value, flags=re.I)
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return date.fromisoformat(value)
        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", value):
            month, day, year = (int(part) for part in value.split("/"))
            if day > 12 or month == day:
                return date(year, month, day)
            return None  # Don't guess ambiguous numeric dates.
        for fmt in ("%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%b %d %Y"):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
    except ValueError:
        pass
    return None


def _parse_amount(value: str) -> Decimal | None:
    """Copy an explicitly stated USD amount, never calculate a balance."""
    match = re.fullmatch(
        r"(?:USD[ \t]*\$?[ \t]*|US\$[ \t]*|\$[ \t]*)?"
        r"(?P<number>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)(?:[ \t]+USD)?",
        value,
        re.I,
    )
    if not match:
        return None
    try:
        amount = Decimal(match.group("number").replace(",", ""))
        return amount if 0 <= amount <= Decimal("999999999") else None
    except InvalidOperation:
        return None


def _typed_label(field: str, value: str) -> Any:
    if not _meaningful(value):
        return None
    if field in {"issue_date", "service_date"}:
        return parse_literal_date(value)
    if field == "amount_claimed":
        return _parse_amount(value)
    if field == "notice_type":
        token = value.casefold().replace("-", "_").replace(" ", "_")
        return token if token in _TYPES else None
    if field == "delivery_method":
        token = _norm(value).replace("-", "_").replace(" ", "_")
        aliases = {
            "personal_delivery": "personal",
            "personal_service": "personal",
            "personally_delivered": "personal",
            "hand_delivered": "personal",
            "hand_delivery": "personal",
            "in_person": "personal",
            "substituted_service": "substituted",
            "posted_and_mailed": "post_and_mail",
        }
        token = aliases.get(token, token)
        return token if token in _DELIVERIES else None
    return value


def _unknown(field: str) -> Any:
    return "unknown" if field in {"notice_type", "delivery_method"} else None


def validate_extracted_fields(text: str, raw: NoticeFacts) -> tuple[NoticeFacts, tuple[str, ...]]:
    """Apply uniquely labeled values; conflicts and non-grounded facts stay unknown.

    For model-only names, address and reason, require verbatim normalized
    presence in the sanitized document. Do not infer a service date or delivery
    method from another date or a mention of mailing. All results still go
    through the existing human confirmation gate.
    """
    updates: dict[str, Any] = {}
    confidence: dict[str, float] = {}
    for field, names in _LABELS.items():
        previous = getattr(raw, field)
        values = labeled_values(text, names)
        distinct = {_norm(value) for value in values}
        parsed = [_typed_label(field, value) for value in values]
        equivalent = bool(
            parsed and parsed[0] is not None and all(value == parsed[0] for value in parsed)
        )
        if values and parsed[0] is not None and (len(distinct) == 1 or equivalent):
            # A literal, unique, explicit label is stronger than a model guess.
            value = parsed[0]
            score = 0.0 if value == "unknown" else _LABEL_CONFIDENCE
        elif values and len(distinct) > 1:
            value, score = _unknown(field), 0.0
        elif values and field != "notice_type":
            # Explicit blank, ambiguous or unparseable label is unresolved.
            value, score = _unknown(field), 0.0
        elif field == "notice_type":
            # Natural-language headings may need classification rather than a
            # literal enum. Never claim this classification is legally verified.
            value = previous
            score = min(_MODEL_CAP, raw.confidence.get(field, 0.0))
        elif field in {"issue_date", "service_date", "delivery_method", "amount_claimed"}:
            # Do not relabel an unrelated date/amount or treat a mention of mail
            # as evidence that this notice was served that way.
            value, score = _unknown(field), 0.0
        elif isinstance(previous, str) and _meaningful(previous) and _norm(previous) in _norm(text):
            value = previous
            score = min(_MODEL_CAP, raw.confidence.get(field, 0.0))
        else:
            value, score = _unknown(field), 0.0
        updates[field] = value
        confidence[field] = 0.0 if value in (None, "unknown") else max(0.0, min(1.0, score))

    corrected = NoticeFacts.model_validate(
        {**raw.model_dump(), **updates, "confidence": confidence}
    )
    changed = tuple(field for field in _LABELS if getattr(raw, field) != getattr(corrected, field))
    return corrected, changed

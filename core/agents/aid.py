"""Offline, jurisdiction-aware matching of source-checked public referrals."""

from datetime import date
from pathlib import Path

import yaml

from core.state import AidResource, CaseState, Jurisdiction
from data.legal_aid.schema import Directory, Entry

MAX_SOURCE_AGE_DAYS = 180
ROOT = Path(__file__).resolve().parents[2] / "data/legal_aid"
CONTACT_WARNING = (
    "Contact the organization to confirm eligibility, availability and current contact details. "
    "No representation is guaranteed."
)


def load_directory(path: Path) -> Directory:
    """Load a local YAML catalog; no network or case data transmission."""
    return Directory.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def source_is_current(entry: Entry, as_of: date) -> bool:
    """Skip pending, future-dated or stale entries; this is a freshness policy, not law."""
    return (
        entry.status == "source_checked"
        and entry.source_checked_on is not None
        and 0 <= (as_of - entry.source_checked_on).days <= MAX_SOURCE_AGE_DAYS
    )


def _normalize(value: str | None, *, county: bool = False) -> str:
    label = " ".join((value or "").casefold().replace(".", "").split())
    if county:
        label = label.removesuffix(" county").strip()
    return label


def _matches(entry: Entry, loc: Jurisdiction, kind: str | None) -> bool:
    """Use explicitly confirmed scopes; missing locality never matches a local entry."""
    if entry.counties and _normalize(loc.county, county=True) not in {
        _normalize(value, county=True) for value in entry.counties
    }:
        return False
    if entry.cities and _normalize(loc.city) not in {_normalize(value) for value in entry.cities}:
        return False
    return not entry.notice_types or kind in entry.notice_types


def _available(root: Path, code: str, today: date) -> list[Entry]:
    try:
        directory = load_directory(root / f"{code.lower()}.yaml")
    except (OSError, ValueError, yaml.YAMLError):
        return []
    if directory.state != code:
        return []
    return [entry for entry in directory.entries if source_is_current(entry, today)]


def _resource(entry: Entry) -> AidResource:
    return AidResource(
        resource_id=entry.resource_id,
        name=entry.name,
        url=str(entry.url) if entry.url else None,
        synthetic=False,
        kind=entry.kind,
        coverage=entry.coverage,
        description=entry.description,
        eligibility=entry.eligibility,
        phone=entry.phone,
        contact_instructions=entry.contact_instructions,
        source_urls=[str(value) for value in entry.source_urls],
        source_checked_on=entry.source_checked_on,
        urgent_priority=entry.urgent,
    )


def aid(
    state: CaseState,
    root: Path | None = None,
    *,
    as_of: date | None = None,
) -> dict[str, list[AidResource]]:
    """Match confirmed location; fall back to a nationwide directory when uncertain.

    Urgency changes presentation order, not eligibility or availability.
    """
    base = root or ROOT
    today = as_of or date.today()
    loc = state.jurisdiction
    kind = state.facts.notice_type if state.facts else None
    if (
        "summons" in state.flags
        or state.deadline_inputs.review_answers.get("court_papers_received") == "yes"
    ):
        kind = "petition_summons"
    entries: list[Entry] = []
    if (
        state.facts_confirmed
        and loc is not None
        and loc.confidence >= 0.8
        and "CONFIRM_LOCATION" not in loc.local_rules_flags
        and loc.state != "US"
    ):
        entries = [
            entry for entry in _available(base, loc.state, today) if _matches(entry, loc, kind)
        ]

    urgent = bool(state.deadline and state.deadline.urgent) or (
        kind == "petition_summons" or "urgent" in state.flags
    )
    # Local resources first, except that prompt intake/navigation comes first in
    # urgent cases. A phone number is not a claim of 24/7 availability.
    entries.sort(
        key=lambda entry: (
            not entry.urgent if urgent else False,
            not bool(entry.counties or entry.cities),
            not bool(entry.phone),
            entry.name.casefold(),
        )
    )
    # Keep national navigation available even when a state has matching entries.
    national = [
        entry
        for entry in _available(base, "US", today)
        if not entry.notice_types or kind in entry.notice_types
    ]
    resources = [_resource(entry) for entry in entries]
    resources.extend(_resource(entry) for entry in national)
    if not resources:
        resources.append(
            AidResource(
                name="No current source-checked directory entry available.",
                description="Seek qualified local legal assistance promptly.",
                eligibility=CONTACT_WARNING,
                synthetic=False,
            )
        )
    return {"aid": resources}

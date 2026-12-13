"""Fictional end-to-end scenarios. Never use these sources outside evaluation."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from core.state import Jurisdiction, NoticeFacts, NoticeType, RawInput
from knowledge.schema import Chunk

ROOT = Path(__file__).resolve().parent
FIXTURE_DATE = date(2030, 1, 2)


@dataclass(frozen=True)
class Scenario:
    """Expected workflow outcome, independent of model output."""

    name: str
    kind: NoticeType
    state: str
    expected_flag: str | None = None
    confirm: bool = True
    missing_service: bool = False
    uncertain_location: bool = False
    skip_draft: bool = False
    demo: bool = False
    wrong_source: bool = False
    low_confidence: bool = False


def scenarios() -> tuple[Scenario, ...]:
    """Return immutable synthetic scenarios for both supported states."""
    return (
        Scenario("ca_pending_rule", "pay_or_quit", "CA"),
        Scenario("ny_pending_rule", "rent_demand", "NY"),
        Scenario("ca_cure", "cure_or_quit", "CA"),
        Scenario("ny_termination", "no_fault_termination", "NY"),
        Scenario("low_confidence_confirmed", "pay_or_quit", "CA", low_confidence=True),
        Scenario("reject_facts", "pay_or_quit", "CA", "unconfirmed", confirm=False),
        Scenario("missing_service", "rent_demand", "NY", "unconfirmed", missing_service=True),
        Scenario("ambiguous_location", "pay_or_quit", "CA", "unconfirmed", uncertain_location=True),
        Scenario("unknown_notice", "unknown", "CA", "unknown"),
        Scenario("court_papers", "petition_summons", "NY", "summons"),
        Scenario("unsupported_state", "rent_demand", "TX", "unsupported"),
        Scenario("skip_drafts", "rent_demand", "NY", skip_draft=True),
        Scenario("wrong_state_source", "pay_or_quit", "CA", wrong_source=True),
        Scenario("urgent_synthetic_demo", "pay_or_quit", "CA", demo=True),
    )


def fixture_facts(scenario: Scenario) -> NoticeFacts:
    """Ground truth for a clearly imaginary notice, not a legal template."""
    address = {
        "CA": "900 Imaginary Street, Los Angeles, CA 90012",
        "NY": "901 Imaginary Street, New York, NY 10001",
        "TX": "902 Imaginary Street, Houston, TX 77002",
    }[scenario.state]
    return NoticeFacts(
        notice_type=scenario.kind,
        issue_date=date(2030, 1, 1),
        service_date=None if scenario.missing_service else FIXTURE_DATE,
        delivery_method="personal",
        tenant_name="Fictional Eval Tenant",
        landlord_name="Fictional Eval Owner",
        property_address=address,
        amount_claimed=Decimal("100.00"),
        stated_reason="Fictional notice for workflow evaluation",
        confidence={
            field: 0.5 if scenario.low_confidence and field == "notice_type" else 0.99
            for field in NoticeFacts.model_fields
            if field != "confidence"
        },
    )


def raw_input(scenario: Scenario) -> RawInput:
    """Only the urgent scenario uses the explicitly synthetic graph planner."""
    return RawInput(scenario="urgent" if scenario.demo else "normal")


def confirmed_location(location: Jurisdiction, scenario: Scenario) -> Jurisdiction:
    """Simulate a reviewer confirming a fixture, never an actual tenant."""
    if scenario.uncertain_location:
        return location
    return location.model_copy(
        update={
            "confidence": 1.0,
            "local_rules_flags": [
                flag for flag in location.local_rules_flags if flag != "CONFIRM_LOCATION"
            ],
        }
    )


def fixture_source(scenario: Scenario) -> Chunk:
    """Inject clearly labeled, nonlegal content into the research validator.

    'synthetic=False' deliberately simulates the public-source input contract
    inside this test only. The fake URL is reserved, text says test only,
    and the chunk is never saved in an index or returned to real app users.
    """
    topic_text = {
        "pay_or_quit": "pay rent or quit notice",
        "rent_demand": "rent demand notice",
        "cure_or_quit": "cure or quit lease violation notice",
        "no_fault_termination": "termination notice no fault tenancy",
        "petition_summons": "court petition",
    }.get(scenario.kind, "fictional notice")
    return Chunk(
        chunk_id="eval_fixture",
        text=f"This test-only {topic_text} is a fictional workflow example.",
        state=("NY" if scenario.state == "CA" else "CA")
        if scenario.wrong_source
        else scenario.state,
        source_url="https://example.invalid/evaluation-only",
        section="TEST ONLY",
        authority_level="government",
        topic_tags=[scenario.kind],
        retrieved_date=date(2026, 12, 13),
        source_id="eval_fixture",
        title="TEST ONLY - fictional evaluation source",
        audience="tenant",
        stage="court" if scenario.kind == "petition_summons" else "pre_court",
    )


class FixtureSearch:
    """Deliberately return the supplied chunk even if the state does not match."""

    def __init__(self, chunk: Chunk) -> None:
        self.chunk = chunk
        self.requests: list[tuple[str, str, set[str] | None]] = []

    def search(self, query: str, state: str, topics: set[str] | None = None) -> list[Chunk]:
        self.requests.append((query, state, topics))
        return [self.chunk]

    def search_for_court(
        self,
        state: str,
        *,
        county: str | None = None,
        city: str | None = None,
    ) -> list[Chunk]:
        """Inject test-only court-stage evidence."""
        return self.search("petition_summons", state, {"petition_summons"})

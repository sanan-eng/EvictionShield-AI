"""Validated shared contracts; no legal rules are implemented here."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from core.safety.disclaimers import DEMO_WARNING as WARNING
from core.safety.disclaimers import DISCLAIMER

NoticeType = Literal[
    "pay_or_quit",
    "cure_or_quit",
    "no_fault_termination",
    "rent_demand",
    "petition_summons",
    "unknown",
]


class Model(BaseModel):
    """Reject unexpected boundary fields."""

    model_config = ConfigDict(extra="forbid")


class RawInput(Model):
    """Synthetic fixture selection, not a real document."""

    scenario: Literal[
        "normal", "low_confidence", "unknown", "urgent", "summons", "unsupported", "ny"
    ] = "normal"


class NoticeFacts(Model):
    """Extracted notice fields."""

    notice_type: NoticeType
    issue_date: date | None = None
    service_date: date | None = None
    delivery_method: Literal["personal", "substituted", "post_and_mail", "mail", "unknown"] = (
        "unknown"
    )
    amount_claimed: Decimal | None = None
    landlord_name: str | None = None
    tenant_name: str | None = None
    property_address: str | None = None
    stated_reason: str | None = None
    confidence: dict[str, float] = Field(default_factory=dict)


class Jurisdiction(Model):
    """Resolved location."""

    state: str = Field(pattern=r"^[A-Z]{2}$")
    county: str | None = None
    city: str | None = None
    local_rules_flags: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


ReviewAnswer = Literal["yes", "no", "unsure"]


class DeadlineInputs(Model):
    """Printed notice facts, extracted locally or supplied by the user. Not legal rules."""

    printed_period_days: int | None = Field(default=None, ge=1, le=3660)
    printed_deadline: date | None = None
    printed_period_unit: Literal["calendar_days", "court_days", "business_days"] | None = None
    applicability_confirmed: bool = Field(default=False, strict=True)
    review_answers: dict[str, ReviewAnswer] = Field(default_factory=dict, max_length=30)


class CountingSource(Model):
    """Public source reference for a conditional counting calculation."""

    url: str
    section: str
    retrieved: date
    access: Literal["indexed_official", "full_official"]


class SourceCountResult(Model):
    """Conditional information, never a reviewed response or court deadline."""

    counted_date: date | None = None
    service_date: date | None = None
    period_days: int | None = None
    day_count: Literal["court_days", "calendar_days"] | None = None
    calculation_steps: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    sources: list[CountingSource] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    calendar_through: date | None = None


class DeadlineResult(Model):
    """Auditable deadline assessment, possibly unavailable."""

    response_deadline: date | None = None
    source_count: SourceCountResult | None = None
    calculation_steps: list[str]
    rule_id: str
    source_url: str
    rule_effective_date: date | None = None
    assumptions: list[str] = Field(default_factory=list)
    source_section: str | None = None
    source_retrieved_date: date | None = None
    calendar_source_url: str | None = None
    calendar_source_section: str | None = None
    calendar_retrieved_date: date | None = None
    reviewed_by: str | None = None
    reviewed_on: date | None = None
    reviewed_through: date | None = None
    verify_warning: str = WARNING
    disclaimer: str = DISCLAIMER
    urgent: bool = False
    synthetic: bool = True


class Citation(Model):
    """Source metadata."""

    chunk_id: str
    source_url: str
    section: str | None = None
    authority_level: Literal["statute", "court", "legal_aid", "government", "live_unverified"]
    effective_or_retrieved_date: date


class RightsSummary(Model):
    """Research output."""

    summary: str
    removed_claims: int = 0
    citations: list[Citation] = Field(default_factory=list)


class ActionPlan(Model):
    """Suggested next steps."""

    steps: list[str]


class Draft(Model):
    """Reviewable, non-filing draft."""

    title: str
    body: str
    approved: bool = False
    review_required: bool = True
    review_banner: str = "REVIEW REQUIRED — not a court filing."
    disclaimer: str = DISCLAIMER
    verify_warning: str = WARNING


class AidResource(Model):
    """Public navigation resource, never a guarantee of legal assistance."""

    name: str
    url: str | None = None
    synthetic: bool = True
    resource_id: str | None = None
    kind: Literal["legal_aid", "tenant_hotline", "referral_directory", "court_self_help"] | None = (
        None
    )
    coverage: str | None = None
    description: str | None = None
    eligibility: str | None = None
    phone: str | None = None
    contact_instructions: str | None = None
    source_urls: list[str] = Field(default_factory=list)
    source_checked_on: date | None = None
    urgent_priority: bool = False


class AuditEvent(Model):
    """Non-sensitive workflow event."""

    node: str
    message: str


class CaseState(Model):
    """Shared graph state."""

    raw_input: RawInput
    facts: NoticeFacts | None = None
    facts_confirmed: bool = False
    deadline_inputs: DeadlineInputs = Field(default_factory=DeadlineInputs)
    jurisdiction: Jurisdiction | None = None
    deadline: DeadlineResult | None = None
    rights: RightsSummary | None = None
    action_plan: ActionPlan | None = None
    drafts: list[Draft] = Field(default_factory=list)
    aid: list[AidResource] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    audit_log: list[AuditEvent] = Field(default_factory=list)

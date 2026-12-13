"""Presentation-only helpers; never calculate legal dates or fabricate progress."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal
from urllib.parse import urlsplit

from core.safety.disclaimers import COURT_PAPERS_WARNING
from core.state import CaseState, DeadlineResult, SourceCountResult
from rules.source_estimate import source_count

NOTICE_LABELS = {
    "pay_or_quit": "Pay rent or leave",
    "rent_demand": "Rent demand",
    "cure_or_quit": "Correct a stated issue or leave",
    "no_fault_termination": "Termination notice",
    "petition_summons": "Court summons or petition",
    "unknown": "Not sure / unknown",
}
DELIVERY_LABELS = {
    "personal": "Handed to me in person",
    "substituted": "Delivered to another person",
    "post_and_mail": "Posted and mailed",
    "mail": "Mail",
    "unknown": "Not sure",
}
AGENTS = (
    ("Document", ("document",)),
    ("Jurisdiction", ("jurisdiction_agent",)),
    ("Legal research", ("research", "court_research")),
    ("Deadline & plan", ("planner",)),
    ("Legal aid", ("aid_before_draft", "urgent", "legal_aid_agent", "escalation")),
    ("Preparation templates", ("drafting",)),
)
NODE_LABELS = {node: title for title, nodes in AGENTS for node in nodes}


@dataclass(frozen=True)
class DeadlineDisplay:
    """UI status, not an independent legal determination."""

    value: date | None
    status: str
    reviewed: bool


def deadline_display(result: DeadlineResult | None, *, fictional: bool) -> DeadlineDisplay:
    """Withhold unreviewed dates; synthetic dates only appear in the fictional UI."""
    if result is None or result.response_deadline is None:
        return DeadlineDisplay(None, "Not established", False)
    if result.synthetic:
        if fictional:
            return DeadlineDisplay(result.response_deadline, "Fictional example — not law", False)
        return DeadlineDisplay(None, "Synthetic result withheld", False)
    reviewed = bool(
        result.reviewed_by
        and result.reviewed_on
        and result.reviewed_through
        and result.source_section
        and result.source_retrieved_date
        and result.calendar_source_url
        and result.calendar_source_section
        and result.calendar_retrieved_date
        and result.rule_effective_date
        and safe_link(result.source_url)
        and safe_link(result.calendar_source_url)
        and "TODO_VERIFY" not in result.model_dump_json()
        and result.reviewed_on <= date.today() <= result.reviewed_through
    )
    if not reviewed:
        return DeadlineDisplay(None, "Legal review missing or expired", False)
    return DeadlineDisplay(
        result.response_deadline,
        "Review recorded — confirm with legal help",
        True,
    )


def safe_link(url: str | None) -> bool:
    """Only offer normal HTTPS links; never execute content as a URL or HTML."""
    if not url:
        return False
    try:
        parsed = urlsplit(url)
        return bool(
            parsed.scheme == "https"
            and parsed.hostname
            and not parsed.username
            and not parsed.password
            and parsed.port in (None, 443)
            and not any(ord(char) < 32 for char in url)
        )
    except ValueError:
        return False


@dataclass(frozen=True)
class CaseAlert:
    """An alert grounded in case facts or an explicit workflow flag."""

    level: Literal["error", "warning"]
    message: str


def has_court_papers(case: CaseState) -> bool:
    """Respect both extracted notice type and the user's court-paper answer."""
    return bool(
        "summons" in case.flags
        or (case.facts and case.facts.notice_type == "petition_summons")
        or case.deadline_inputs.review_answers.get("court_papers_received") == "yes"
    )


def displayed_source_count(
    case: CaseState, *, fictional: bool = False, today: date | None = None
) -> SourceCountResult | None:
    """Display only a fresh matching deterministic result, never a synthetic/legal date."""
    result = case.deadline
    if (
        fictional
        or not result
        or result.synthetic
        or result.response_deadline
        or not result.source_count
        or not result.source_count.counted_date
        or set(case.flags)
        & {"summons", "unknown", "unsupported", "unconfirmed", "facts_unconfirmed"}
    ):
        return None
    # Recheck the bounded public dataset and confirmed facts on each display.
    current = source_count(case, as_of=today)
    return current if current == result.source_count else None


def case_alerts(
    case: CaseState, *, fictional: bool = False, today: date | None = None
) -> list[CaseAlert]:
    """Use actual signals, not a universal urgency warning or an inferred legal deadline."""
    if has_court_papers(case):
        message = COURT_PAPERS_WARNING
        if fictional:
            message = (
                "Fictional court-paper scenario. A real case would require immediate legal help."
            )
        return [CaseAlert("error", message)]

    now = today or date.today()
    display = deadline_display(case.deadline, fictional=fictional)
    alerts: list[CaseAlert] = []
    flagged_urgent = bool("urgent" in case.flags or (case.deadline and case.deadline.urgent))
    # The proximity threshold is for prioritizing help, not calculating law.
    if fictional:
        if flagged_urgent:
            alerts.append(CaseAlert("error", "Fictional urgent scenario. Legal help comes first."))
    elif (
        display.reviewed
        and display.value
        and (flagged_urgent or display.value <= now + timedelta(days=3))
    ):
        alerts.append(
            CaseAlert(
                "error",
                "Urgent: the calculated notice date is close or has passed. "
                "Contact qualified legal assistance promptly.",
            )
        )
    elif flagged_urgent:
        alerts.append(
            CaseAlert(
                "error",
                "This review was flagged for prompt attention. "
                "The legal deadline is not confirmed; "
                "contact qualified legal assistance promptly.",
            )
        )
    conditional = displayed_source_count(case, fictional=fictional, today=now)
    if (
        conditional
        and conditional.counted_date
        and conditional.counted_date <= now + timedelta(days=3)
        and conditional.counted_date != case.deadline_inputs.printed_deadline
    ):
        alerts.append(
            CaseAlert(
                "warning",
                "The conditional source count is close or has passed. "
                "It is not a legal deadline. Contact qualified legal assistance promptly.",
            )
        )
    # A notice-printed date is a separate warning signal, never a calculated legal date.
    printed = case.deadline_inputs.printed_deadline
    if (
        not fictional
        and case.facts_confirmed
        and printed is not None
        and printed <= now + timedelta(days=3)
        and not (display.reviewed and display.value == printed)
    ):
        timing = "has passed" if printed < now else "is today or coming up"
        alerts.append(
            CaseAlert(
                "warning",
                f"The requested date printed on your notice {timing}. "
                "This is not a verified legal deadline. Contact qualified legal help promptly.",
            )
        )

    for flag, message in (
        ("unknown", "The notice type needs clarification. Legal help can identify the next step."),
        (
            "unsupported",
            "This location is outside the current rule coverage. Find local legal help.",
        ),
        (
            "unconfirmed",
            "Some essential notice facts need confirmation. Legal help can check them.",
        ),
    ):
        if flag in case.flags:
            alerts.append(CaseAlert("warning", message))
    return alerts


@dataclass(frozen=True)
class DeadlineGuidance:
    """Human-readable status for a missing, withheld or available date."""

    title: str
    metric: str
    detail: str


def deadline_guidance(case: CaseState, *, fictional: bool = False) -> DeadlineGuidance:
    """Explain why a date is absent without implying that review has succeeded."""
    if has_court_papers(case):
        return DeadlineGuidance(
            "Court response date needs separate review",
            "Court papers",
            "The notice-date calculator covers certain pre-court notices, not court papers.",
        )
    if "unknown" in case.flags:
        return DeadlineGuidance(
            "Notice type needs clarification",
            "Clarify notice",
            "Identify the notice type before a legal date can be calculated.",
        )
    if "unsupported" in case.flags:
        return DeadlineGuidance(
            "Location not yet supported",
            "Outside coverage",
            "The current rule coverage does not establish a deadline for this location.",
        )
    if "unconfirmed" in case.flags or "facts_unconfirmed" in case.flags:
        return DeadlineGuidance(
            "Confirm notice details",
            "Facts needed",
            "Review the delivery date, notice type and rental location with legal help.",
        )
    display = deadline_display(case.deadline, fictional=fictional)
    if display.value is not None:
        return DeadlineGuidance(
            display.value.strftime("%b %d, %Y"),
            "Review recorded" if display.reviewed else "Fictional only",
            display.status,
        )
    if case.deadline and case.deadline.response_deadline is not None:
        detail = (
            "A fictional example cannot be used as a real deadline."
            if case.deadline.synthetic
            else "The calculated date cannot be displayed because review metadata is incomplete "
            "or expired."
        )
        return DeadlineGuidance("Deadline review required", "Review pending", detail)
    conditional = displayed_source_count(case, fictional=fictional)
    if conditional is not None:
        return DeadlineGuidance(
            "Official-source counting estimate",
            "Source-backed count",
            "The standard count is available below; individual legal deadline not confirmed.",
        )
    return DeadlineGuidance(
        "Legal deadline needs review",
        "Review pending",
        "Review the notice dates, official sources and calculation checks below. "
        "Qualified legal assistance can confirm which deadline applies.",
    )


def aid_first(case: CaseState, *, fictional: bool = False) -> bool:
    """Keep legal help ahead of deadlines and drafts on urgent or uncertain cases."""
    return bool(
        case_alerts(case, fictional=fictional)
        or deadline_display(case.deadline, fictional=fictional).value is None
    )


def agent_statuses(
    completed: set[str], pending: tuple[str, ...], *, started: bool
) -> list[tuple[str, str]]:
    """Reflect completed node updates, never an invented percentage or model trace."""
    statuses = []
    terminal = started and not pending
    for title, nodes in AGENTS:
        if any(node in completed for node in nodes):
            status = "Ran"
        elif terminal:
            status = "Not run"
        else:
            status = "Waiting"
        statuses.append((title, status))
    return statuses


def confidence_label(value: float) -> str:
    """Distinguish reported confidence from proof of correctness."""
    if not 0 <= value <= 1:
        return "Not scored · check"
    return f"{value:.0%} · {'check carefully' if value < 0.8 else 'check against notice'}"

"""Deterministic, editable preparation templates; never generate legal claims."""

from pathlib import Path

from core.safety.disclaimers import DRAFT_WARNING
from core.state import CaseState, Draft, NoticeFacts

RULES_ROOT = Path(__file__).resolve().parents[2] / "rules"
REVIEW_WARNING = (
    f"{DRAFT_WARNING} Do not rely on this template or sending it to meet or extend "
    "a deadline. Seek legal help promptly."
)
MAX_DRAFT_LENGTH = 20_000


def can_draft(state: CaseState) -> bool:
    """Require confirmed critical facts and a supported, confirmed jurisdiction."""
    facts = state.facts
    loc = state.jurisdiction
    return bool(
        state.facts_confirmed
        and facts is not None
        and facts.notice_type not in ("unknown", "petition_summons")
        and facts.service_date is not None
        and facts.delivery_method != "unknown"
        and loc is not None
        and loc.confidence >= 0.8
        and "CONFIRM_LOCATION" not in loc.local_rules_flags
        and (RULES_ROOT / loc.state.lower()).is_dir()
    )


def validate_draft_body(body: str) -> str:
    """Reject empty, excessively large or non-printable edited text."""
    if not body.strip() or len(body) > MAX_DRAFT_LENGTH:
        raise ValueError("Enter a nonempty draft of at most 20,000 characters.")
    if any(not char.isprintable() and char not in "\n\r\t" for char in body):
        raise ValueError("Remove unsupported control characters from the draft.")
    return body


def _notice_details(facts: NoticeFacts) -> str:
    """Use only typed, confirmed values; never interpolate arbitrary notice prose."""
    label = {
        "pay_or_quit": "pay-or-quit notice",
        "rent_demand": "rent demand",
        "cure_or_quit": "cure-or-quit notice",
        "no_fault_termination": "termination notice",
    }[facts.notice_type]
    issued = f" dated {facts.issue_date.isoformat()}" if facts.issue_date else ""
    return (
        f"I received a document described as a {label}{issued}. "
        f"My recorded service date is "
        f"{facts.service_date.isoformat() if facts.service_date else '[date]'}."
    )


def _letter(facts: NoticeFacts) -> tuple[str, str]:
    """Select neutral questions by notice type, not by state-specific legal rules."""
    title, request = {
        "pay_or_quit": (
            "Request for rent account clarification",
            "Please provide an itemized rent account, including the months, amounts, "
            "payments and credits you used to prepare the notice.",
        ),
        "rent_demand": (
            "Request for rent demand clarification",
            "Please provide a breakdown of the balance listed in the rent demand, "
            "including the rental periods, payments and credits.",
        ),
        "cure_or_quit": (
            "Request for details about the stated concern",
            "Please identify the specific concern, the relevant dates and the action "
            "you are asking me to take. Please provide any records you are relying on.",
        ),
        "no_fault_termination": (
            "Request for termination notice clarification",
            "Please clarify the stated reason for the notice and provide copies of "
            "the documents you used to prepare it.",
        ),
    }[facts.notice_type]
    amount = ""
    if facts.notice_type in ("pay_or_quit", "rent_demand") and facts.amount_claimed is not None:
        value = facts.amount_claimed
        # Bound rendering and do not turn a claimed amount into an admission of debt.
        exponent = value.as_tuple().exponent
        if (
            value.is_finite()
            and 0 <= value <= 999_999_999
            and isinstance(exponent, int)
            and exponent >= -2
        ):
            amount = f"\nThe amount shown on the notice is USD {value:,.2f}."
    body = (
        "Dear [landlord or property manager],\n\n"
        f"{_notice_details(facts)}{amount}\n\n"
        f"{request}\n\n"
        "Please send your response in writing to [preferred contact method].\n\n"
        "Sincerely,\n[Your name]"
    )
    return title, body


def _evidence(facts: NoticeFacts) -> str:
    """Prepare a private checklist tailored to the confirmed notice category."""
    items = [
        "Original notice, all pages and attachments.",
        "Envelope, delivery records and notes about when and how it was received.",
        "Lease or rental agreement and any amendments.",
        "Messages and letters about the notice.",
    ]
    if facts.notice_type in ("pay_or_quit", "rent_demand"):
        items += [
            "Rent receipts, bank records and payment confirmations.",
            "Rent account statements, disputed charges and records of any credits.",
        ]
    elif facts.notice_type == "cure_or_quit":
        items += [
            "Records related to the stated concern, such as dated photos or messages.",
            "Records of any steps already taken to address the concern.",
        ]
    else:
        items += [
            "Earlier renewal or termination notices, if available.",
            "Records related to the stated reason for termination.",
        ]
    missing = []
    for label, value in (
        ("tenant name", facts.tenant_name),
        ("landlord name", facts.landlord_name),
        ("rental address", facts.property_address),
        ("notice issue date", facts.issue_date),
    ):
        if not value:
            missing.append(label)
    if missing:
        items.append("Check missing notice details: " + ", ".join(missing) + ".")
    return "\n".join(f"[ ] {item}" for item in items)


def _questions(facts: NoticeFacts) -> str:
    """Questions, not conclusions about rights, defenses or legal dates."""
    questions = [
        "What kind of notice is this, and what should I do next?",
        "What is the correct deadline for my situation?",
        "Do local rules or special housing protections apply?",
        "Should I send this letter, change it, or take another step instead?",
    ]
    if facts.notice_type in ("pay_or_quit", "rent_demand"):
        questions.append("How can I check the rent balance and document any payments or credits?")
    elif facts.notice_type == "cure_or_quit":
        questions.append(
            "What information should I gather about the concern described in the notice?"
        )
    else:
        questions.append("What information is needed to assess the stated reason for termination?")
    return "\n".join(f"- {question}" for question in questions)


def drafting(state: CaseState, *, demo: bool = False) -> dict[str, list[Draft]]:
    """Build three unapproved preparation templates without computing any date.

    Drafts are intentionally deterministic: no source excerpts, model calls,
    private text, guessed facts, legal arguments or court filings are generated.
    """
    if not can_draft(state) or state.facts is None:
        return {"drafts": []}
    synthetic = demo or bool(state.deadline and state.deadline.synthetic)
    prefix = "DEMO: " if synthetic else ""
    warning = REVIEW_WARNING
    if not state.deadline or state.deadline.response_deadline is None:
        warning += " No response deadline established."
    if synthetic:
        warning += " Synthetic example only; do not send."
    templates = [
        _letter(state.facts),
        ("Evidence checklist (private)", _evidence(state.facts)),
        ("Questions for legal aid (private)", _questions(state.facts)),
    ]
    return {
        "drafts": [
            Draft(title=prefix + title, body=body, verify_warning=warning)
            for title, body in templates
        ]
    }

"""Fail-closed rule review checks; a fingerprint detects post-review edits."""

import hashlib
import json
from datetime import date
from pathlib import Path

from rules.attestation import ROOT, attestation_blockers
from rules.exceptions import UnverifiedRuleError
from rules.schema import Rule


def fingerprint(rule: Rule) -> str:
    """Hash normalized rule content, excluding the stored fingerprint itself."""
    content = rule.model_dump(mode="json", exclude={"review_fingerprint"})
    encoded = json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def metadata_blockers(rule: Rule, as_of: date) -> list[str]:
    """List metadata blockers. This does not independently certify legal accuracy."""
    blockers: list[str] = []
    if "TODO_VERIFY" in rule.model_dump_json():
        blockers.append("TODO_VERIFY remains")
    if rule.test_only:
        blockers.append("TEST-ONLY rule")
    if rule.notice_type in {"unknown", "petition_summons"}:
        blockers.append("Court papers or unknown notice types are outside this deadline engine")
    if not rule.reviewed_by or not rule.reviewed_by.strip() or rule.reviewed_on is None:
        blockers.append("Qualified reviewer identity and review date missing")
    if rule.reviewed_on is not None and rule.reviewed_on > as_of:
        blockers.append("Review date is in the future")
    if rule.holiday_calendar != "reviewed_dates":
        blockers.append("Explicit reviewed holiday calendar required")
    if rule.default_delivery is not None:
        blockers.append("Delivery method must not be defaulted for a real case")
    if (
        not isinstance(rule.delivery_adjustments, dict)
        or "personal" not in rule.delivery_adjustments
    ):
        blockers.append("Reviewed personal-delivery adjustment required")

    review = rule.review
    if review is None:
        blockers.append(
            "Source sections, calendar provenance, location and coverage review missing"
        )
    else:
        if not review.valid_from <= as_of <= review.valid_through:
            blockers.append("Assessment date outside reviewed coverage")
        if isinstance(rule.effective_date, date) and review.valid_from < rule.effective_date:
            blockers.append("Review coverage predates rule effective date")
        if rule.reviewed_on is not None and (
            review.source_retrieved_date > rule.reviewed_on
            or review.calendar_retrieved_date > rule.reviewed_on
            or rule.reviewed_on > review.valid_through
        ):
            blockers.append("Source/review dates are inconsistent")
        if isinstance(rule.judicial_closed, list) and isinstance(rule.judicial_open, list):
            if any(
                not review.valid_from <= day <= review.valid_through
                for day in rule.judicial_closed + rule.judicial_open
            ):
                blockers.append("Calendar override outside reviewed coverage")
    nonempty_hash = rule.review_fingerprint
    if not nonempty_hash:
        blockers.append("Reviewed fingerprint missing")
    elif nonempty_hash != fingerprint(rule):
        blockers.append("Rule changed since fingerprint was recorded")
    return blockers


def review_blockers(rule: Rule, as_of: date, *, root: Path = ROOT) -> list[str]:
    """Require both complete metadata and a trusted detached external signature."""
    return metadata_blockers(rule, as_of) + attestation_blockers(
        rule, fingerprint(rule), as_of, root=root
    )


def require_review(rule: Rule, as_of: date, *, root: Path = ROOT) -> None:
    """Reject every production rule with missing, outdated or changed metadata."""
    blockers = review_blockers(rule, as_of, root=root)
    if blockers:
        raise UnverifiedRuleError("Unverified rule: " + "; ".join(blockers) + ".")

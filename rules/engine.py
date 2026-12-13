"""Deterministic, fail-closed deadline calculation."""

from datetime import date, timedelta
from pathlib import Path
from typing import cast

import yaml

from core.safety.disclaimers import URGENT_DEADLINE_WARNING, VERIFIED_DEADLINE_WARNING
from core.state import DeadlineInputs, DeadlineResult, Jurisdiction, NoticeFacts
from rules.approval import require_review
from rules.arithmetic import advance_counted_days
from rules.calendars import Mode, is_open
from rules.exceptions import MissingFactsError, RuleError, UnverifiedRuleError
from rules.schema import Delivery, Rule


def load_rule(path: Path) -> Rule:
    """Load and validate a YAML rule."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        raise RuleError("Invalid rule YAML; no deadline can be computed.") from None
    return Rule.model_validate(data)


def _advance(start: date, count: int, mode: Mode, rule: Rule) -> date:
    return advance_counted_days(start, count, lambda day: is_open(day, rule, mode))


def _require_applicability(
    rule: Rule,
    facts: NoticeFacts,
    jurisdiction: Jurisdiction,
    inputs: DeadlineInputs,
    today: date,
) -> None:
    """Apply conservative real-case gates before performing arithmetic."""
    review = rule.review
    if review is None:
        raise UnverifiedRuleError("Unverified rule: no applicability review.")
    service = cast(date, facts.service_date)
    questions: list[str] = []
    if not jurisdiction.city or not jurisdiction.county:
        questions.append("What city and county is the rental property in?")
    if facts.delivery_method != "personal":
        questions.append(
            "Was the notice personally handed to you? Other service methods "
            "require separate legal verification of completed service."
        )
    if service > today or (facts.issue_date and facts.issue_date > service):
        questions.append("What was the actual date the notice was personally delivered?")
    if inputs.printed_period_days is None:
        questions.append("How many days does the notice itself give you?")
    elif inputs.printed_period_days != rule.period_days:
        questions.append(
            "The stated notice period differs from the reviewed rule. "
            "Ask legal help which period applies."
        )
    if inputs.printed_period_unit is not None and inputs.printed_period_unit != rule.day_count:
        questions.append(
            "The stated day-count unit differs from the reviewed rule. "
            "Ask legal help which counting method applies."
        )
    if inputs.review_answers.get("court_papers_received") != "no":
        questions.append("Confirm whether any court papers were received before using this rule.")
    if inputs.review_answers.get("service_agrees") != "yes":
        questions.append("Confirm the actual delivery details with legal assistance.")
    if inputs.review_answers.get("special_housing") != "no":
        questions.append("Ask legal help to determine whether special housing rules apply.")
    if not inputs.applicability_confirmed:
        questions.append(
            "Has qualified legal help confirmed this rule applies to your notice, "
            "including local rules and any special housing protections?"
        )
    if questions:
        raise MissingFactsError(questions)
    if not any(
        item.city.strip().casefold() == (jurisdiction.city or "").strip().casefold()
        and item.county.strip().casefold() == (jurisdiction.county or "").strip().casefold()
        for item in review.locations
    ):
        raise RuleError("Local rules require separate verification for this city and county.")
    # The ZIP resolver marks local rules as unknown; the explicit legal applicability
    # confirmation and reviewed location above address this flag only.
    if set(jurisdiction.local_rules_flags) - {"TODO_VERIFY_LOCAL_RULES"}:
        raise RuleError("Local or location exceptions require separate verification.")
    if not review.valid_from <= service <= review.valid_through:
        raise UnverifiedRuleError("Service date outside reviewed coverage.")


def compute(
    facts: NoticeFacts,
    jurisdiction: Jurisdiction,
    *,
    rules_root: Path | None = None,
    as_of: date | None = None,
    allow_test_rules: bool = False,
    inputs: DeadlineInputs | None = None,
) -> DeadlineResult:
    """Compute only a covered pre-court notice; callers confirm extracted facts."""
    questions = []
    if facts.notice_type == "unknown":
        questions.append("What type of notice did you receive?")
    if facts.notice_type == "petition_summons" or (
        inputs is not None and inputs.review_answers.get("court_papers_received") == "yes"
    ):
        raise RuleError("Court papers require immediate legal assistance, not this notice engine.")
    if facts.service_date is None:
        questions.append("On what date were you served the notice?")
    if jurisdiction.confidence < 0.8:
        questions.append("In which state is the rental property located?")
    for field in ("notice_type", "service_date", "delivery_method"):
        if facts.confidence.get(field, 1.0) < 0.8:
            questions.append(f"Please confirm the {field.replace('_', ' ')}.")
    if questions:
        raise MissingFactsError(questions)
    root = rules_root or Path(__file__).resolve().parent
    path = root / jurisdiction.state.lower() / f"{facts.notice_type}.yaml"
    if not path.is_file():
        raise RuleError("Unsupported jurisdiction or notice type; seek legal aid.")
    rule = load_rule(path)
    if rule.state != jurisdiction.state or rule.notice_type != facts.notice_type:
        raise RuleError("Rule jurisdiction or notice type mismatch.")
    if "TODO_VERIFY" in rule.model_dump_json():
        raise UnverifiedRuleError(f"Unverified rule: {rule.rule_id} contains TODO_VERIFY.")
    today = as_of or date.today()
    deadline_inputs = inputs or DeadlineInputs()
    if rule.test_only:
        if not allow_test_rules:
            raise UnverifiedRuleError("TEST-ONLY rule blocked outside explicit testing.")
    else:
        require_review(rule, today, root=root)
        _require_applicability(rule, facts, jurisdiction, deadline_inputs, today)

    service = cast(date, facts.service_date)
    effective = cast(date, rule.effective_date)
    if service < effective:
        raise UnverifiedRuleError("Rule not effective on service date.")
    period = cast(int, rule.period_days)
    assumptions: list[str] = []
    method = facts.delivery_method
    if method == "unknown":
        if rule.default_delivery is None:
            raise MissingFactsError(["How was the notice delivered to you?"])
        method = rule.default_delivery
        assumptions.append(f"Delivery method defaulted to {method} by rule.")
    adjustments = rule.delivery_adjustments
    if isinstance(adjustments, str):
        raise UnverifiedRuleError("Unverified delivery adjustments.")
    adjustment = adjustments.get(cast(Delivery, method))
    if adjustment is None or isinstance(adjustment, str):
        raise UnverifiedRuleError("Unverified rule for this delivery method.")
    mode = cast(Mode, rule.day_count)
    start = service - timedelta(days=1) if rule.start_counting == "day_of_service" else service
    deadline = _advance(start, period, mode, rule)
    steps = [
        f"Served {service.isoformat()}; {rule.start_counting}.",
        f"Count {period} {mode}: {deadline.isoformat()}.",
    ]
    deadline = _advance(deadline, adjustment.add_days, adjustment.day_count, rule)
    steps.append(
        f"Delivery {method}: add {adjustment.add_days} "
        f"{adjustment.day_count}; {deadline.isoformat()}."
    )
    if rule.rollover == "next_open_day":
        rollover_mode = "court_days" if mode == "court_days" else "business_days"
        for _ in range(370):
            if is_open(deadline, rule, rollover_mode):
                break
            deadline += timedelta(days=1)
        else:
            raise RuleError("No open rollover day found.")
        steps.append(f"Roll forward to open day: {deadline.isoformat()}.")
    review = rule.review if not rule.test_only else None
    if review is not None:
        if not review.valid_from <= deadline <= review.valid_through:
            raise UnverifiedRuleError("Deadline outside reviewed coverage.")
        if deadline_inputs.printed_deadline and deadline_inputs.printed_deadline != deadline:
            raise RuleError(
                "The printed deadline and reviewed calculation differ; "
                "seek legal help to resolve the conflict."
            )
        if not deadline_inputs.printed_deadline:
            assumptions.append("No printed deadline supplied; compare with the original notice.")
        steps.insert(0, "Pre-court notice calculation only; not a court-answer or eviction date.")
    if as_of is None:
        assumptions.append(f"Assessment date defaulted to local date {today.isoformat()}.")
    return DeadlineResult(
        response_deadline=deadline,
        calculation_steps=steps,
        rule_id=rule.rule_id,
        source_url=rule.source_url,
        rule_effective_date=effective,
        assumptions=assumptions,
        urgent=(deadline - today).days <= 3,
        synthetic=rule.test_only,
        source_section=review.source_section if review else None,
        source_retrieved_date=review.source_retrieved_date if review else None,
        calendar_source_url=review.calendar_source_url if review else None,
        calendar_source_section=review.calendar_source_section if review else None,
        calendar_retrieved_date=review.calendar_retrieved_date if review else None,
        reviewed_by=rule.reviewed_by if review else None,
        reviewed_on=rule.reviewed_on if review else None,
        reviewed_through=review.valid_through if review else None,
        verify_warning=("TEST-ONLY, not law. " if rule.test_only else "")
        + (URGENT_DEADLINE_WARNING if (deadline - today).days <= 3 else VERIFIED_DEADLINE_WARNING),
    )

"""Conservative, source-backed standard notice arithmetic; never legal approval."""

from datetime import date

import yaml

from core.state import CaseState, CountingSource, SourceCountResult
from rules.coverage import load_coverage
from rules.exceptions import RuleError
from rules.source_research import count_from_service, load_research

MAX_SOURCE_AGE_DAYS = 90


def source_count(case: CaseState, *, as_of: date | None = None) -> SourceCountResult:
    """Use locally curated sources, after confirmation, for an explicitly conditional count."""
    now = as_of or date.today()
    facts, loc, inputs = case.facts, case.jurisdiction, case.deadline_inputs
    if not case.facts_confirmed or facts is None or loc is None:
        return SourceCountResult(blockers=["Confirm the notice and rental location first."])
    if (
        facts.notice_type == "petition_summons"
        or "summons" in case.flags
        or inputs.review_answers.get("court_papers_received") != "no"
    ):
        return SourceCountResult(
            blockers=["Confirm that you have no court papers; court dates need separate review."]
        )
    try:
        rule = load_research(loc.state, facts.notice_type)
    except (OSError, ValueError, yaml.YAMLError):
        return SourceCountResult(blockers=["Official-source counting data could not be validated."])
    if not rule or rule.notice_type != facts.notice_type:
        return SourceCountResult(blockers=["No matching source-backed counting method."])

    blockers: list[str] = []
    coverage = load_coverage(loc.state)
    topic = coverage.topic(facts.notice_type) if coverage else None
    statewide = bool(
        coverage
        and topic
        and topic.capability == "conditional_count"
        and coverage.current(now)
        and loc.county
        and coverage.contains_county(loc.county)
    )
    service = facts.service_date
    if (
        loc.confidence < 0.8
        or not loc.city
        or not loc.county
        or set(loc.local_rules_flags) - {"TODO_VERIFY_LOCAL_RULES"}
        or not statewide
        or not rule.estimate_required_answers
    ):
        blockers.append("Confirm a city and a recognized county within the state.")
    if any(
        facts.confidence.get(k, 0.0) < 0.8
        for k in ("notice_type", "service_date", "delivery_method")
    ):
        blockers.append("Confirm notice category, service date and delivery method.")
    if (
        service is None
        or service > now
        or (facts.issue_date is not None and facts.issue_date > service)
    ):
        blockers.append("Confirm a valid completed service date that is not in the future.")
    if facts.delivery_method != rule.delivery_method:
        blockers.append("Only completed personal delivery is covered.")
    if inputs.review_answers.get("service_agrees") != "yes":
        blockers.append("Confirm the reported service date and method.")
    if inputs.review_answers.get("special_housing") != "no":
        blockers.append("Clarify special housing protections before using the ordinary count.")
    if inputs.printed_period_days != rule.period_days:
        blockers.append("Confirm the written notice period matches this source-backed method.")
    if inputs.printed_period_unit not in (None, rule.day_count):
        blockers.append("The notice specifies a different counting method.")
    if any(not 0 <= (now - s.retrieved).days <= MAX_SOURCE_AGE_DAYS for s in rule.sources):
        blockers.append("Official-source snapshot is stale or future-dated; refresh it.")
    if not rule.calendar_from <= now <= rule.calendar_through:
        blockers.append("The counting calendar has expired or is not yet in coverage.")
    if service is not None and not rule.calendar_from <= service <= rule.calendar_through:
        blockers.append("Service date is outside the published calendar coverage.")
    for key, expected in rule.estimate_required_answers.items():
        if inputs.review_answers.get(key) != expected:
            blockers.append("Clarify the notice-specific check: " + key.replace("_", " ") + ".")
    if blockers or service is None:
        return SourceCountResult(blockers=blockers)
    try:
        counted, steps = count_from_service(rule, service)
    except (RuleError, OverflowError) as exc:
        return SourceCountResult(blockers=[str(exc)])
    if inputs.printed_deadline is not None and inputs.printed_deadline != counted:
        return SourceCountResult(
            blockers=["The printed date differs from the standard count; resolve the conflict."]
        )
    return SourceCountResult(
        counted_date=counted,
        service_date=service,
        period_days=rule.period_days,
        day_count=rule.day_count,
        calculation_steps=steps,
        calendar_through=rule.calendar_through,
        sources=[CountingSource.model_validate(s.model_dump()) for s in rule.sources],
        assumptions=[
            "This is the ordinary counting method in the currently published sources, "
            "conditional on its applicability on the service date.",
            "Completed personal service and matching written period, as confirmed by you.",
            "Assumes no local, federal, special housing or emergency exception; "
            "this has not been independently determined.",
            "Statewide baseline only; the reported city/county is not an independently "
            "verified address or local-law determination.",
            rule.calendar_scope,
            "No attorney approval or legal finding that the notice is valid; "
            "not a court-answer date or an eviction date.",
        ]
        + (
            []
            if inputs.printed_deadline is not None
            else ["No printed requested date supplied; compare against the original notice."]
        ),
    )

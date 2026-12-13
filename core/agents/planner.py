"""Deterministic deadline and nonlegal preparation checklist."""

from pathlib import Path
from typing import Any

from core.safety.disclaimers import DEADLINE_WARNING
from core.state import ActionPlan, CaseState, DeadlineResult
from rules.engine import compute
from rules.exceptions import MissingFactsError, RuleError, UnverifiedRuleError
from rules.source_estimate import source_count


def planner(state: CaseState, rules_root: Path | None = None) -> dict[str, Any]:
    """Never delegate dates to a model; stop on unavailable rules."""
    if not state.facts_confirmed or state.facts is None or state.jurisdiction is None:
        raise ValueError("Facts must be confirmed")
    steps = [
        "Keep the original notice and delivery records.",
        "Gather lease, payment records and correspondence.",
        "Contact qualified legal assistance.",
    ]
    try:
        result = compute(
            state.facts,
            state.jurisdiction,
            rules_root=rules_root,
            inputs=state.deadline_inputs,
        )
    except (RuleError, OSError, ValueError, ImportError, RuntimeError) as exc:
        questions = exc.questions if isinstance(exc, MissingFactsError) else []
        # Only controlled engine errors can contain an actionable reason.
        reason = (
            str(exc)
            if isinstance(exc, RuleError)
            else "Rule data or calendar could not be loaded safely."
        )
        label = (
            "Unverified rule: no date calculated."
            if isinstance(exc, UnverifiedRuleError)
            else "No date calculated."
        )
        conditional = source_count(state) if isinstance(exc, UnverifiedRuleError) else None
        if conditional is not None and conditional.counted_date is not None:
            label = "No independently reviewed legal deadline; conditional source count available."
        result = DeadlineResult(
            source_count=conditional,
            calculation_steps=[label, reason],
            rule_id="TODO_VERIFY",
            source_url="TODO_VERIFY",
            synthetic=False,
            verify_warning=DEADLINE_WARNING,
        )
        steps = [
            *questions,
            *(conditional.blockers if conditional else []),
            "Ask legal assistance to confirm the applicable date and any exceptions.",
            *steps,
        ]
    else:
        steps.insert(
            0,
            f"Calculated pre-court notice date: {result.response_deadline}. "
            f"{result.verify_warning}",
        )
        if result.urgent:
            steps.insert(0, "Contact qualified legal assistance immediately.")
    return {"deadline": result, "action_plan": ActionPlan(steps=steps)}

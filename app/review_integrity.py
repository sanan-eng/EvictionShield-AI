"""Recheck a saved or in-memory reviewed result before showing it again."""

from pathlib import Path

from core.safety.disclaimers import DEADLINE_WARNING
from core.state import ActionPlan, CaseState, DeadlineResult
from rules.engine import compute


def revalidate_review(
    case: CaseState, *, fictional: bool, rules_root: Path | None = None
) -> CaseState:
    """Fail closed on changed, expired or revoked review evidence.

    Reuse the deterministic engine; never treat a stored result as proof.
    """
    old = case.deadline
    if fictional or not old or not old.response_deadline:
        return case
    if case.facts_confirmed and case.facts and case.jurisdiction and not old.synthetic:
        try:
            current = compute(
                case.facts, case.jurisdiction, rules_root=rules_root, inputs=case.deadline_inputs
            )
            if (
                current.response_deadline == old.response_deadline
                and current.rule_id == old.rule_id
            ):
                return case.model_copy(update={"deadline": current})
        except (OSError, ValueError, RuntimeError, ImportError):
            pass
    return case.model_copy(
        update={
            "deadline": DeadlineResult(
                calculation_steps=[
                    "Independent review could not be revalidated. Start a new review."
                ],
                rule_id="TODO_VERIFY",
                source_url="TODO_VERIFY",
                verify_warning=DEADLINE_WARNING,
                synthetic=False,
            ),
            "action_plan": ActionPlan(
                steps=["Contact qualified legal assistance to confirm the date."]
            ),
            "drafts": [],
        }
    )

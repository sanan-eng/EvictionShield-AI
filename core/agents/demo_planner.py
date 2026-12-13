"""Synthetic planner; never calculates a legal deadline."""

from datetime import date
from typing import Any

from core.state import ActionPlan, CaseState, DeadlineResult


def planner(state: CaseState) -> dict[str, Any]:
    """Return a fixed test fixture only after confirmation."""
    if not state.facts_confirmed:
        raise ValueError("Facts must be confirmed")
    urgent = state.raw_input.scenario == "urgent"
    return {
        "deadline": DeadlineResult(
            response_deadline=date(2030, 1, 3 if urgent else 10),
            calculation_steps=["Synthetic fixture, not calculated"],
            rule_id="TODO_VERIFY",
            source_url="TODO_VERIFY",
            urgent=urgent,
        ),
        "action_plan": ActionPlan(steps=["DEMO: gather records and seek legal assistance."]),
    }

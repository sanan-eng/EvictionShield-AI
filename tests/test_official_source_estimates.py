"""Conditional official-source arithmetic must never enter the reviewed deadline field."""

from datetime import date, timedelta
from unittest.mock import patch

import pytest

from app.presentation import deadline_display, displayed_source_count
from core.agents.planner import planner
from core.state import DeadlineResult
from rules.engine import compute
from rules.exceptions import UnverifiedRuleError
from rules.source_estimate import source_count
from scripts.demo_source_estimates import REFERENCE_DATE, sample_case


@pytest.mark.parametrize("state,expected", [("CA", 16), ("NY", 23)])
def test_source_count_case(state, expected):
    case = sample_case(state)
    result = source_count(case, as_of=REFERENCE_DATE)
    assert result.counted_date == date(2026, 12, expected)
    assert not result.blockers and result.sources and result.assumptions
    assert "response_deadline" not in result.model_dump()
    assert all(s.url.startswith("https://") for s in result.sources)
    with pytest.raises(UnverifiedRuleError):
        compute(case.facts, case.jurisdiction, inputs=case.deadline_inputs, as_of=REFERENCE_DATE)


@pytest.mark.parametrize(
    "field,value",
    [
        ("court_papers_received", "yes"),
        ("court_papers_received", "unsure"),
        ("service_agrees", "no"),
        ("special_housing", "yes"),
        ("special_housing", "unsure"),
        ("ca_payment_details", "no"),
        ("ca_other_charges", "yes"),
        ("ca_other_charges", "unsure"),
    ],
)
def test_answer_gate(field, value):
    case = sample_case("CA")
    case.deadline_inputs.review_answers[field] = value
    result = source_count(case, as_of=REFERENCE_DATE)
    assert result.counted_date is None and result.blockers and not result.calculation_steps


@pytest.mark.parametrize("state", ["CA", "NY"])
@pytest.mark.parametrize(
    "field,value",
    [
        ("printed_period_days", 30),
        ("printed_period_unit", "business_days"),
        ("printed_deadline", date(2026, 12, 31)),
    ],
)
def test_conflicting_notice_details_refused(state, field, value):
    case = sample_case(state)
    case.deadline_inputs = case.deadline_inputs.model_copy(update={field: value})
    result = source_count(case, as_of=REFERENCE_DATE)
    assert result.counted_date is None and result.blockers and not result.calculation_steps


def test_no_estimate_from_uncertain_or_changed_facts():
    case = sample_case("NY")
    case.facts_confirmed = False
    assert source_count(case, as_of=REFERENCE_DATE).counted_date is None
    case.facts_confirmed = True
    case.facts.confidence["service_date"] = 0.5
    assert source_count(case, as_of=REFERENCE_DATE).counted_date is None
    case.facts.confidence["service_date"] = 1.0
    case.facts.delivery_method = "mail"
    assert source_count(case, as_of=REFERENCE_DATE).counted_date is None
    case.facts.delivery_method = "personal"
    case.jurisdiction.city = "Buffalo"
    case.jurisdiction.county = "Erie"
    assert source_count(case, as_of=REFERENCE_DATE).counted_date == date(2026, 12, 23)
    case.jurisdiction.county = "Not a county"
    assert source_count(case, as_of=REFERENCE_DATE).counted_date is None


def test_service_and_freshness():
    case = sample_case("CA")
    case.facts.service_date = REFERENCE_DATE + timedelta(days=1)
    assert source_count(case, as_of=REFERENCE_DATE).counted_date is None
    case.facts.service_date = date(2026, 12, 11)
    for assessment in (date(2026, 12, 12), date(2027, 2, 1), date(2027, 4, 1)):
        assert source_count(case, as_of=assessment).counted_date is None


@pytest.mark.parametrize(
    "state,service,assessment,expected",
    [
        ("CA", date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 29)),
        ("NY", date(2026, 12, 15), date(2026, 12, 16), date(2026, 12, 29)),
        ("NY", date(2026, 12, 18), date(2026, 12, 19), None),
        ("NY", date(2026, 12, 12), date(2026, 12, 13), None),
        ("CA", date(2027, 1, 29), date(2027, 1, 30), None),
        ("CA", date(2026, 11, 25), date(2026, 12, 13), date(2026, 12, 2)),
        ("NY", date(2026, 6, 19), date(2026, 12, 13), None),
    ],
)
def test_calendar_cases(state, service, assessment, expected):
    case = sample_case(state)
    case.facts.service_date = service
    case.deadline_inputs.printed_deadline = None
    result = source_count(case, as_of=assessment)
    assert result.counted_date == expected


@pytest.mark.parametrize("state", ["CA", "NY"])
def test_planner_computes_separate_field_and_preserves_review_gate(state):
    case = sample_case(state)
    with patch(
        "core.agents.planner.source_count",
        side_effect=lambda c: source_count(c, as_of=REFERENCE_DATE),
    ):
        output = planner(case)
    case.deadline = output["deadline"]
    assert case.deadline.response_deadline is None
    assert case.deadline.source_count.counted_date is not None
    assert not deadline_display(case.deadline, fictional=False).reviewed
    assert displayed_source_count(case, today=REFERENCE_DATE)
    assert displayed_source_count(case, fictional=True, today=REFERENCE_DATE) is None
    # A stale or forged result must not be visible, including after the fact date changes.
    case.deadline.source_count.counted_date += timedelta(days=30)
    assert displayed_source_count(case, today=REFERENCE_DATE) is None


def test_source_only_result_is_not_a_reviewed_date():
    case = sample_case("CA")
    case.deadline = DeadlineResult(
        calculation_steps=[],
        rule_id="pending",
        source_url="pending",
        source_count=source_count(case, as_of=REFERENCE_DATE),
        synthetic=False,
    )
    assert not deadline_display(case.deadline, fictional=False).value
    assert displayed_source_count(case, today=REFERENCE_DATE)
    case.deadline.synthetic = True
    assert not displayed_source_count(case, today=REFERENCE_DATE)


def test_graph_keeps_source_count_out_of_reviewed_deadline():
    from langgraph.types import Command

    from core.graph import build_graph

    case = sample_case("NY")
    graph = build_graph(demo=False)
    config = {"configurable": {"thread_id": "source-count-fictional-test"}}
    graph.invoke(case.model_dump(), config)
    assert graph.get_state(config).next == ("confirm",)
    with patch(
        "core.agents.planner.source_count",
        side_effect=lambda c: source_count(c, as_of=REFERENCE_DATE),
    ):
        output = graph.invoke(
            Command(
                resume={
                    "confirmed": True,
                    "facts": case.facts.model_dump(),
                    "jurisdiction": case.jurisdiction.model_dump(),
                    "deadline_inputs": case.deadline_inputs.model_dump(),
                }
            ),
            config,
        )
    result = DeadlineResult.model_validate(output["deadline"])
    assert result.response_deadline is None
    assert result.source_count.counted_date == date(2026, 12, 23)
    assert output["aid"]


def test_streamlit_card_labels_estimate_separately(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(
        "app.source_rule_view.displayed_source_count",
        lambda case, fictional=False: displayed_source_count(
            case, fictional=fictional, today=REFERENCE_DATE
        ),
    )
    app = AppTest.from_string(
        """
import streamlit as st
from app.source_rule_view import render_source_count
from core.state import DeadlineResult
from scripts.demo_source_estimates import sample_case, REFERENCE_DATE
from rules.source_estimate import source_count
case = sample_case("NY")
case.deadline = DeadlineResult(
    calculation_steps=[], rule_id="pending", source_url="pending",
    source_count=source_count(case, as_of=REFERENCE_DATE), synthetic=False,
)
render_source_count(case, fictional=False)
""",
        default_timeout=30,
    ).run()
    assert not app.exception
    assert any(
        m.label == "Conditional counted day — not your confirmed deadline"
        and m.value == "2026-12-23"
        for m in app.metric
    )
    assert any("do not rely on it as a legal deadline" in w.value for w in app.warning)

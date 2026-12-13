"""Official-source research fixtures do not bypass real-case approval."""

from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from core.state import DeadlineInputs, Jurisdiction, NoticeFacts
from rules.engine import compute, load_rule
from rules.exceptions import RuleError, UnverifiedRuleError
from rules.source_research import ResearchRule, illustrate, load_research


@pytest.mark.parametrize(
    "state,example,expected",
    [
        ("CA", "ordinary", "2026-12-16"),
        ("CA", "holiday", "2026-12-29"),
        ("CA", "year_end", "2027-01-05"),
        ("NY", "ordinary", "2026-12-23"),
        ("NY", "includes_holiday", "2026-12-29"),
        ("NY", "year_end", "2027-01-04"),
        ("CA", "outside_calendar", None),
        ("NY", "outside_calendar", None),
        ("NY", "holiday_end", None),
        ("NY", "weekend_end", None),
    ],
)
def test_example(state, example, expected):
    rule = load_research(state)
    assert rule is not None
    outcome = illustrate(rule, example)
    assert "FICTIONAL" in outcome.warning
    assert "response_deadline" not in outcome.model_dump()
    if expected is None:
        assert outcome.refusal and outcome.illustration_date is None
        assert not outcome.calculation_steps
    else:
        assert not outcome.refusal
        assert outcome.illustration_date == date.fromisoformat(expected)
        assert sum("counted day" in step for step in outcome.calculation_steps) == rule.period_days


@pytest.mark.parametrize("state,kind,days", [("CA", "pay_or_quit", 3), ("NY", "rent_demand", 14)])
def test_production_candidates_are_still_blocked(state, kind, days):
    rule = load_rule(Path("rules") / state.lower() / f"{kind}.yaml")
    research = load_research(state)
    assert research is not None
    assert rule.period_days == research.period_days == days
    assert rule.day_count == research.day_count
    assert rule.start_counting == research.start_counting
    assert rule.source_url in {source.url for source in research.sources}
    assert not rule.reviewed_by and not rule.review_fingerprint
    with pytest.raises(UnverifiedRuleError, match="TODO_VERIFY"):
        compute(
            NoticeFacts(
                notice_type=kind, service_date=date(2026, 12, 9), delivery_method="personal"
            ),
            Jurisdiction(state=state, city="Example", county="Example", confidence=1),
            inputs=DeadlineInputs(printed_period_days=days, applicability_confirmed=True),
            as_of=date(2026, 12, 13),
        )


def test_source_validation_and_no_arbitrary_case_date():
    rule = load_research("CA")
    assert rule is not None
    with pytest.raises(RuleError, match="predefined"):
        illustrate(rule, "2026-12-09")
    with pytest.raises(ValidationError):
        ResearchRule.model_validate({**rule.model_dump(), "calendar_through": "2026-12-01"})
    data = rule.model_dump()
    data["sources"][0]["url"] = "https://example.invalid"
    with pytest.raises(ValidationError):
        ResearchRule.model_validate(data)
    assert load_research("../ca") is None
    assert load_research("TX") is None


def test_holiday_treatment_is_distinct():
    ca = load_research("CA")
    ny = load_research("NY")
    assert ca is not None and ny is not None
    assert any("2026-12-25: skipped" in s for s in illustrate(ca, "holiday").calculation_steps)
    assert any(
        "2026-12-25: counted" in s for s in illustrate(ny, "includes_holiday").calculation_steps
    )


def test_offline_ui_has_source_based_demo(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("DEMO_MODE", "true")
    app = AppTest.from_file("app/main.py", default_timeout=30).run()
    app.checkbox(key="consent").check().run()
    app.radio(key="entry_mode").set_value("offline").run()
    assert not app.exception
    assert any(
        widget.label == "Illustrative final counted day" and widget.value == "2026-12-16"
        for widget in app.metric
    )
    app.selectbox(key="source_demo_state").set_value("NY").run()
    app.selectbox(key="source_demo_example").set_value("ordinary").run()
    assert not app.exception
    assert any(
        widget.label == "Illustrative final counted day" and widget.value == "2026-12-23"
        for widget in app.metric
    )
    app.selectbox(key="source_demo_example").set_value("holiday_end").run()
    assert not app.exception
    assert not any(widget.label == "Illustrative final counted day" for widget in app.metric)

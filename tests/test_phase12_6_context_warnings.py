"""Context-sensitive, non-discouraging warnings without changing legal gates."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.presentation import aid_first, case_alerts, deadline_display, deadline_guidance
from core.safety.disclaimers import DISCLAIMER, WELCOME_NOTICE
from core.state import CaseState, DeadlineInputs, DeadlineResult, NoticeFacts, RawInput

ROOT = Path(__file__).resolve().parents[1]
TODAY = date.today()


def case(**updates: object) -> CaseState:
    """Synthetic data only: no actual tenant notice or reviewer."""
    data = {
        "raw_input": RawInput(),
        "facts": NoticeFacts(notice_type="pay_or_quit"),
        "facts_confirmed": True,
    }
    data.update(updates)
    return CaseState.model_validate(data)


def reviewed_result(day: date, *, urgent: bool = False) -> DeadlineResult:
    """Metadata-only fixture for exercising presentation, not legal approval."""
    return DeadlineResult(
        response_deadline=day,
        calculation_steps=["TEST-ONLY"],
        rule_id="TEST-ONLY",
        source_url="https://example.invalid/test",
        rule_effective_date=TODAY,
        source_section="TEST-ONLY",
        source_retrieved_date=TODAY,
        calendar_source_url="https://example.invalid/calendar",
        calendar_source_section="TEST-ONLY",
        calendar_retrieved_date=TODAY,
        reviewed_by="Synthetic fixture, not a real reviewer",
        reviewed_on=TODAY,
        reviewed_through=TODAY + timedelta(days=30),
        urgent=urgent,
        synthetic=False,
    )


def test_welcome_is_informative_without_blanket_warning():
    app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=30).run()
    assert not app.exception
    assert not app.warning
    assert not app.error
    assert any(WELCOME_NOTICE == item.value for item in app.caption)
    assert any(DISCLAIMER == item.value for item in app.caption)
    assert any("Find legal help without uploading" in item.label for item in app.expander)


def test_normal_reviewed_date_is_not_urgent():
    state = case(deadline=reviewed_result(TODAY + timedelta(days=8)))
    assert case_alerts(state, today=TODAY) == []
    assert not aid_first(state)
    assert deadline_guidance(state).metric == "Review recorded"


@pytest.mark.parametrize("offset", [-2, 0, 3])
def test_reviewed_date_near_or_past_prioritizes_help(offset: int):
    state = case(deadline=reviewed_result(TODAY + timedelta(days=offset)))
    alerts = case_alerts(state, today=TODAY)
    assert len(alerts) == 1 and alerts[0].level == "error"
    assert "calculated notice date" in alerts[0].message
    assert aid_first(state)


@pytest.mark.parametrize("offset", [-4, 0, 3])
def test_confirmed_printed_date_is_separate_from_legal_deadline(offset: int):
    state = case(deadline_inputs=DeadlineInputs(printed_deadline=TODAY + timedelta(days=offset)))
    alerts = case_alerts(state, today=TODAY)
    assert len(alerts) == 1 and alerts[0].level == "warning"
    assert "printed on your notice" in alerts[0].message
    assert "not a verified legal deadline" in alerts[0].message
    assert deadline_guidance(state).metric == "Review pending"
    assert deadline_display(state.deadline, fictional=False).value is None
    assert aid_first(state)


def test_no_urgency_from_unconfirmed_far_or_fictional_printed_date():
    pending = DeadlineInputs(printed_deadline=TODAY)
    assert not case_alerts(case(facts_confirmed=False, deadline_inputs=pending), today=TODAY)
    assert not case_alerts(case(deadline_inputs=pending), fictional=True, today=TODAY)
    far = DeadlineInputs(printed_deadline=TODAY + timedelta(days=4))
    assert not case_alerts(case(deadline_inputs=far), today=TODAY)


def test_match_between_reviewed_and_printed_dates_has_one_alert():
    day = TODAY + timedelta(days=2)
    state = case(
        deadline=reviewed_result(day), deadline_inputs=DeadlineInputs(printed_deadline=day)
    )
    assert len(case_alerts(state, today=TODAY)) == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"flags": ["summons", "urgent"]},
        {"facts": NoticeFacts(notice_type="petition_summons")},
        {"deadline_inputs": DeadlineInputs(review_answers={"court_papers_received": "yes"})},
    ],
)
def test_court_escalation_overrides_other_alerts(changes: dict[str, object]):
    state = case(**changes)
    alerts = case_alerts(state, today=TODAY)
    assert len(alerts) == 1 and alerts[0].level == "error"
    assert "immediately" in alerts[0].message
    assert deadline_guidance(state).metric == "Court papers"
    assert aid_first(state)


@pytest.mark.parametrize(
    "flag,metric",
    [
        ("unknown", "Clarify notice"),
        ("unsupported", "Outside coverage"),
        ("unconfirmed", "Facts needed"),
    ],
)
def test_escalations_explain_specific_blocker(flag: str, metric: str):
    state = case(flags=[flag])
    alerts = case_alerts(state, today=TODAY)
    assert len(alerts) == 1 and alerts[0].level == "warning"
    assert deadline_guidance(state).metric == metric
    assert aid_first(state)


def test_pending_rule_is_calm_but_still_prioritizes_aid():
    state = case()
    assert not case_alerts(state)
    assert deadline_guidance(state).title == "Legal deadline needs review"
    assert aid_first(state)


def test_unreviewed_result_is_not_promoted_even_if_flagged_urgent():
    withheld = DeadlineResult(
        response_deadline=TODAY,
        calculation_steps=["TEST ONLY"],
        rule_id="TODO_VERIFY",
        source_url="TODO_VERIFY",
        urgent=True,
        synthetic=False,
    )
    state = case(deadline=withheld)
    assert deadline_display(withheld, fictional=False).value is None
    assert deadline_guidance(state).title == "Deadline review required"
    alerts = case_alerts(state)
    assert alerts[0].level == "error"
    assert "not confirmed" in alerts[0].message
    assert TODAY.isoformat() not in alerts[0].message


def test_fictional_urgent_message_cannot_imply_real_case():
    state = case(flags=["urgent"])
    alerts = case_alerts(state, fictional=True)
    assert alerts[0].level == "error"
    assert "Fictional urgent scenario" in alerts[0].message


@pytest.mark.parametrize(
    "scenario,expected_error,expected_metric",
    [
        ("normal", None, "Fictional only"),
        ("urgent", "Fictional urgent", "Fictional only"),
        ("summons", "Fictional court-paper", "Court papers"),
    ],
)
def test_streamlit_offline_alerts_follow_scenario(scenario, expected_error, expected_metric):
    app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=30).run()
    app.checkbox(key="consent").check().run()
    app.radio(key="entry_mode").set_value("offline").run()
    app.selectbox[0].set_value(scenario).run()
    next(widget for widget in app.button if widget.label == "Start review").click().run()
    app._run()
    next(widget for widget in app.checkbox if widget.label.startswith("I checked")).check()
    next(widget for widget in app.button if widget.label == "Confirm and continue").click().run()
    app._run()
    assert not app.exception
    assert any(
        metric.label == "Deadline status" and metric.value == expected_metric
        for metric in app.metric
    )
    errors = [item.value for item in app.error]
    if expected_error:
        assert sum(expected_error in message for message in errors) == 1
    else:
        assert not errors
    assert not any("Do not wait for this tool" in item.value for item in app.warning)


def test_synthetic_date_remains_hidden_in_real_mode():
    synthetic = DeadlineResult(
        response_deadline=TODAY,
        calculation_steps=["TEST ONLY"],
        rule_id="TODO_VERIFY",
        source_url="TODO_VERIFY",
        synthetic=True,
    )
    state = case(deadline=synthetic)
    assert deadline_display(synthetic, fictional=False).value is None
    assert "fictional example" in deadline_guidance(state).detail
    assert TODAY.isoformat() not in deadline_guidance(state).title

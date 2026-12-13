"""Source snapshots and guided factual review cannot certify a real legal deadline."""

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import yaml
from langgraph.types import Command
from streamlit.testing.v1 import AppTest

from app.review_view import rule_metadata_blockers
from app.workspace import ROOT, initial_case, private_review
from core.graph import build_graph
from core.llm.gateway import Gateway
from core.llm.providers.fake import FakeProvider
from core.state import CaseState, DeadlineInputs, Jurisdiction
from knowledge.notice_assessment import (
    MAX_AGE_DAYS,
    baseline_comparison,
    common_questions,
    load_guide,
    questions_for,
    reported_status,
)
from rules.engine import _require_applicability, compute
from rules.exceptions import MissingFactsError, RuleError

LOOKUP = date(2026, 12, 13)
NOTICE = """14-DAY RENT DEMAND
Notice type: rent_demand
Issue date: December 8, 2026
Tenant name: Fictional Tenant
Landlord name: Imaginary Owner
Property address: 725 Imaginary Madison Lane, Apartment 6C, New York, NY 10001
Amount claimed: $4,650.00
Stated reason: Nonpayment of rent
Notice period: Fourteen (14) calendar days.
Requested payment date: December 23, 2026.
Service date: December 9, 2026
Delivery method: Personal delivery
"""
MODEL = '{"notice_type":"rent_demand"}'


@pytest.mark.parametrize(
    ("state", "kind", "number"), [("CA", "pay_or_quit", 3), ("NY", "rent_demand", 14)]
)
def test_current_source_snapshot_scope_and_links(state, kind, number):
    guide = load_guide(state, kind, as_of=LOOKUP)
    assert guide is not None and guide.baseline_days == number
    assert guide.evidence(guide.baseline_chunk).retrieved_date == LOOKUP
    assert all(str(chunk.source_url).startswith("https://") for chunk in guide.chunks)
    assert all(q.source_chunk in {c.chunk_id for c in guide.chunks} for q in guide.questions)
    assert len(questions_for(guide)) == len(common_questions()) + 2


@pytest.mark.parametrize(
    ("state", "kind"),
    [
        ("NY", "pay_or_quit"),
        ("CA", "rent_demand"),
        ("FL", "rent_demand"),
        ("NY", "petition_summons"),
        ("../NY", "rent_demand"),
        ("NY", "../../rent_demand"),
    ],
)
def test_scope_does_not_leak(state, kind):
    assert load_guide(state, kind, as_of=LOOKUP) is None


@pytest.mark.parametrize("days", [-1, MAX_AGE_DAYS + 1])
def test_future_and_stale_source_hidden(days):
    assert load_guide("NY", "rent_demand", as_of=LOOKUP + timedelta(days=days)) is None


@pytest.mark.parametrize("bad", ["url", "citation", "placeholder", "scope"])
def test_tampered_source_snapshot_fails_closed(tmp_path: Path, bad):
    folder = tmp_path / "ny"
    (folder / "assessments").mkdir(parents=True)
    source = ROOT / "knowledge" / "sources" / "ny"
    (folder / "manifest.yaml").write_bytes((source / "manifest.yaml").read_bytes())
    guide = yaml.safe_load((source / "assessments" / "rent_demand.yaml").read_text())
    if bad == "url":
        guide["chunks"][0]["source_url"] = "https://example.invalid/false-source"
    elif bad == "citation":
        guide["baseline_chunk"] = "missing"
    elif bad == "placeholder":
        guide["chunks"][0]["text"] = "TODO_VERIFY"
    else:
        guide["state"] = "CA"
    (folder / "assessments" / "rent_demand.yaml").write_text(yaml.safe_dump(guide))
    assert load_guide("NY", "rent_demand", root=tmp_path, as_of=LOOKUP) is None


def case_for_review():
    outcome = private_review(NOTICE.encode(), ".txt", Gateway([FakeProvider([MODEL])]))
    case = initial_case(outcome.facts, deadline_inputs=outcome.deadline_inputs)
    case.facts_confirmed = True
    assert case.facts and case.jurisdiction
    case.facts.confidence = {"notice_type": 1, "service_date": 1, "delivery_method": 1}
    case.jurisdiction.confidence = 1
    case.jurisdiction.local_rules_flags = ["TODO_VERIFY_LOCAL_RULES"]
    return case


def test_matching_count_cannot_enable_deadline_or_attestation():
    case = case_for_review()
    guide = load_guide("NY", "rent_demand", as_of=LOOKUP)
    assert guide is not None
    assert "numerically" in baseline_comparison(case, guide)
    assert "TODO_VERIFY remains" in rule_metadata_blockers(case)
    assert case.deadline is None and not case.deadline_inputs.applicability_confirmed
    for q in questions_for(guide):
        assert "not legal validation" in reported_status(
            q, ("no" if "yes" in q.concern_on else "yes")
        )
        assert "needs information" in reported_status(q, "unsure")


def test_do_not_compare_unconfirmed_or_mismatched_location():
    case = case_for_review()
    guide = load_guide("NY", "rent_demand", as_of=LOOKUP)
    assert guide
    case.facts_confirmed = False
    assert "No applicable" in baseline_comparison(case, guide)
    case.facts_confirmed = True
    case.jurisdiction = Jurisdiction(state="CA", confidence=1)
    assert "No applicable" in baseline_comparison(case, guide)


@pytest.mark.parametrize("accepted", [True, False])
def test_reported_court_papers_interrupt_routes_to_aid(accepted):
    case = case_for_review()
    case.facts_confirmed = False
    graph = build_graph(demo=False)
    config = {"configurable": {"thread_id": f"court-{accepted}"}}
    graph.invoke(case.model_dump(), config)
    payload = (
        {"confirmed": True, "deadline_inputs": {"review_answers": {"court_papers_received": "yes"}}}
        if accepted
        else {"confirmed": False, "court_papers_reported": True}
    )
    result = CaseState.model_validate(graph.invoke(Command(resume=payload), config))
    assert "summons" in result.flags
    assert result.deadline is None and not result.drafts and result.aid


def test_direct_engine_rejects_court_papers_report():
    case = case_for_review()
    with pytest.raises(RuleError, match="Court papers"):
        compute(
            case.facts,
            case.jurisdiction,
            inputs=DeadlineInputs(review_answers={"court_papers_received": "yes"}),
        )


def test_reported_uncertainty_cannot_be_overridden_by_checker():
    # Isolate review input checks with fictional metadata, not a real rule.
    rule = Mock(period_days=14, day_count="calendar_days", review=Mock())
    case = case_for_review()
    with pytest.raises(MissingFactsError, match="special housing"):
        _require_applicability(
            rule,
            case.facts,
            case.jurisdiction,
            DeadlineInputs(
                printed_period_days=14,
                applicability_confirmed=True,
                review_answers={
                    "court_papers_received": "no",
                    "service_agrees": "yes",
                    "special_housing": "unsure",
                },
            ),
            LOOKUP,
        )


def test_answered_questionnaire_does_not_unlock_pending_rule():
    case = case_for_review()
    case.deadline_inputs = DeadlineInputs(
        printed_period_days=14,
        printed_period_unit="calendar_days",
        printed_deadline=date(2026, 12, 23),
        applicability_confirmed=True,
        review_answers={
            "court_papers_received": "no",
            "service_agrees": "yes",
            "special_housing": "no",
            "ny_good_cause_notice": "yes",
        },
    )
    with pytest.raises(RuleError, match="TODO_VERIFY"):
        compute(case.facts, case.jurisdiction, inputs=case.deadline_inputs)


def _button(app, label):
    return next(item for item in app.button if item.label == label)


def test_ui_questionnaire_reports_missing_attachment_and_preserves_no_legal_date():
    provider = FakeProvider([MODEL], name="ollama", hosted=False)
    with (
        patch("core.llm.gateway.from_env", return_value=Gateway([provider])),
        patch("knowledge.index_store.load_local_retriever", return_value=(None, [])),
        patch("knowledge.web.tavily.from_env", return_value=None),
        patch(
            "app.review_view.load_guide",
            side_effect=lambda state, kind: load_guide(state, kind, as_of=LOOKUP),
        ),
    ):
        app = AppTest.from_file(str(ROOT / "app" / "main.py"), default_timeout=30).run()
        app.checkbox(key="consent").check().run()
        app.radio(key="entry_mode").set_value("private").run()
        next(item for item in app.radio if item.label == "Input format").set_value(
            "Paste text"
        ).run()
        next(item for item in app.text_area if item.label == "Paste the notice here").set_value(
            NOTICE
        ).run()
        _button(app, "Start review").click().run()
        app._run()
        assert not app.exception
        assert next(c for c in app.checkbox if c.label.startswith("Qualified legal")).disabled
        app.radio(key="review_court_papers_received").set_value("no")
        app.radio(key="review_service_agrees").set_value("yes")
        app.radio(key="review_special_housing").set_value("unsure")
        app.radio(key="review_ny_good_cause_notice").set_value("no")
        next(c for c in app.checkbox if c.label.startswith("I checked")).check()
        _button(app, "Confirm and continue").click().run()
        app._run()
        assert not app.exception
        snapshot = app.session_state.graph.get_state(app.session_state.config)
        case = CaseState.model_validate(snapshot.values)
        assert case.deadline_inputs.review_answers["ny_good_cause_notice"] == "no"
        assert case.deadline_inputs.printed_deadline == date(2026, 12, 23)
        assert case.deadline is not None and case.deadline.response_deadline is None
        assert not case.deadline_inputs.applicability_confirmed
        assert any("Potential issue to review" in item.value for item in app.caption)
        assert any("14 days — General minimum" in item.value for item in app.markdown)
        assert any("Dec 23, 2026" in item.value for item in app.subheader)

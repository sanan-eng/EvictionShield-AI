"""Deterministic Phase 12 presentation and Streamlit integration tests."""

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from app.presentation import (
    agent_statuses,
    aid_first,
    confidence_label,
    deadline_display,
    safe_link,
)
from app.workspace import ROOT, initial_case, live_sample_facts, private_facts, sample_bytes
from core.llm.gateway import Gateway
from core.llm.providers.fake import FakeProvider
from core.state import CaseState, DeadlineResult, NoticeFacts, RawInput

APP = ROOT / "app" / "main.py"


def result(**kwargs: object) -> DeadlineResult:
    values = {
        "response_deadline": date(2030, 1, 5),
        "calculation_steps": ["TEST ONLY"],
        "rule_id": "TODO_VERIFY",
        "source_url": "TODO_VERIFY",
        "rule_effective_date": None,
        "synthetic": False,
    }
    values.update(kwargs)
    return DeadlineResult.model_validate(values)


def test_pending_rule_is_never_a_date():
    assert deadline_display(result(), fictional=False).value is None
    assert deadline_display(result(), fictional=True).value is None


def test_synthetic_date_only_visible_in_fictional_mode():
    d = result(synthetic=True)
    assert deadline_display(d, fictional=False).value is None
    display = deadline_display(d, fictional=True)
    assert display.value == d.response_deadline and not display.reviewed
    assert "not law" in display.status


def test_incomplete_expired_and_current_review_metadata():
    # Metadata-only fixture, not a legal approval.
    today = date.today()
    d = result(
        rule_id="TEST-ONLY",
        source_url="https://example.invalid/test",
        rule_effective_date=today,
        source_section="TEST ONLY",
        source_retrieved_date=today,
        calendar_source_url="https://example.invalid/calendar",
        calendar_source_section="TEST",
        calendar_retrieved_date=today,
        reviewed_by="Fictional reviewer",
        reviewed_on=today,
        reviewed_through=today + timedelta(days=1),
    )
    assert deadline_display(d, fictional=False).reviewed
    assert not deadline_display(
        d.model_copy(update={"source_section": None}), fictional=False
    ).reviewed
    assert not deadline_display(
        d.model_copy(update={"reviewed_through": today - timedelta(days=1)}), fictional=False
    ).reviewed
    assert not deadline_display(
        d.model_copy(update={"rule_id": "TODO_VERIFY"}), fictional=False
    ).reviewed


@pytest.mark.parametrize(
    "url",
    [
        None,
        "javascript:alert(1)",
        "http://example.com",
        "https://user:password@example.com",
        "https://x:123",
        "https://",
    ],
)
def test_disallowed_links(url):
    assert not safe_link(url)


def test_https_link_and_status_labels():
    assert safe_link("https://example.invalid/reference")
    assert "check carefully" in confidence_label(0.79)
    assert "Not scored" in confidence_label(2)
    labels = dict(agent_statuses({"document", "jurisdiction_agent"}, ("confirm",), started=True))
    assert labels["Document"] == "Ran" and labels["Legal research"] == "Waiting"
    labels = dict(agent_statuses({"document", "escalation"}, (), started=True))
    assert labels["Legal aid"] == "Ran" and labels["Preparation templates"] == "Not run"


def test_aid_priority_on_uncertainty_and_urgency():
    case = CaseState(raw_input=RawInput(), deadline=result())
    assert aid_first(case)
    case.deadline = result(synthetic=True, urgent=True)
    assert aid_first(case, fictional=True)
    case.deadline = result(synthetic=True)
    assert not aid_first(case, fictional=True)
    case.flags = ["summons"]
    assert aid_first(case, fictional=True)


@pytest.mark.parametrize("state", ["CA", "NY"])
def test_original_fictional_sample_fingerprint(state):
    assert sample_bytes(state).startswith(b"%PDF")


def test_tampered_and_unknown_sample_rejected(tmp_path: Path):
    folder = tmp_path / "eval" / "notices"
    folder.mkdir(parents=True)
    (folder / "notice_00.pdf").write_bytes(b"not a bundled fictional notice")
    with pytest.raises(ValueError, match="changed"):
        sample_bytes("CA", tmp_path)
    with pytest.raises(ValueError, match="Unknown"):
        sample_bytes("TX", tmp_path)


def test_cloud_allowed_only_for_fixed_fictional_sample():
    gateway = Gateway([FakeProvider([])])
    with patch("app.workspace.analyze_notice") as analyze:
        live_sample_facts("CA", gateway)
        assert analyze.call_args.kwargs["synthetic"] is True
        assert "Fictional" in analyze.call_args.args[0]
        private_facts(b"Private notice text", ".txt", gateway)
        assert analyze.call_args.kwargs["synthetic"] is False
        assert analyze.call_args.args[0] == "Private notice text"


def test_missing_zip_is_not_guessed():
    case = initial_case(NoticeFacts(notice_type="unknown", property_address="Unknown"))
    assert case.jurisdiction.state == "ZZ"
    assert case.jurisdiction.confidence == 0
    assert "CONFIRM_LOCATION" in case.jurisdiction.local_rules_flags


def button(app: AppTest, label: str):
    return next(item for item in app.button if item.label == label)


def checkbox(app: AppTest, prefix: str):
    return next(item for item in app.checkbox if item.label.startswith(prefix))


def clean_render(app: AppTest) -> AppTest:
    # Streamlit 1.41.1 AppTest may retain old widgets after st.rerun during one
    # test event; perform a fresh server render without replaying stale widget IDs.
    app._run()
    assert not app.exception
    return app


def flow_start(scenario: str = "normal") -> AppTest:
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    assert not any(item.label == "Start review" for item in app.button)
    app.checkbox(key="consent").check().run()
    app.radio(key="entry_mode").set_value("offline").run()
    app.selectbox[0].set_value(scenario).run()
    with patch("core.llm.gateway.from_env", side_effect=AssertionError("must not call a provider")):
        button(app, "Start review").click().run()
    return clean_render(app)


def snapshot(app: AppTest):
    return app.session_state.graph.get_state(app.session_state.config)


def confirm(app: AppTest) -> None:
    checkbox(app, "I checked").check()
    button(app, "Confirm and continue").click().run()
    clean_render(app)


def test_full_offline_ui_gates_exports_and_reset():
    app = flow_start()
    assert snapshot(app).next == ("confirm",)
    assert snapshot(app).values.get("deadline") is None
    button(app, "Confirm and continue").click().run()
    assert snapshot(app).next == ("confirm",)
    confirm(app)
    assert snapshot(app).next == ("approve",)
    assert not app.get("download_button")
    # Clicking approve without checking must not advance the graph.
    button(app, "Approve and unlock downloads").click().run()
    assert snapshot(app).next == ("approve",)
    app.text_area(key="draft_0").set_value("Edited fictional letter. For review only.")
    checkbox(app, "I reviewed").check()
    button(app, "Approve and unlock downloads").click().run()
    clean_render(app)
    assert not snapshot(app).next
    assert len(app.get("download_button")) == 6
    assert snapshot(app).values["drafts"][0].approved
    assert "Edited fictional letter" in snapshot(app).values["drafts"][0].body
    assert "saved" not in app.session_state
    button(app, "Delete session and saved copy").click().run()
    clean_render(app)
    assert "graph" not in app.session_state and "consent" in app.session_state
    assert not app.checkbox(key="consent").value


def test_skip_drafts_never_exports():
    app = flow_start()
    confirm(app)
    button(app, "Skip templates").click().run()
    clean_render(app)
    assert not snapshot(app).next and not app.get("download_button")


@pytest.mark.parametrize(
    "scenario,flag",
    [("summons", "summons"), ("unknown", "unknown"), ("unsupported", "unsupported")],
)
def test_escalations_show_help_without_drafts(scenario, flag):
    app = flow_start(scenario)
    confirm(app)
    assert not snapshot(app).next
    assert flag in snapshot(app).values["flags"]
    assert not app.get("download_button")
    assert not app.text_area
    assert any("Find legal help" in node.value for node in app.subheader)


def test_unsure_button_routes_to_help():
    app = flow_start()
    button(app, "I'm unsure — find legal help").click().run()
    clean_render(app)
    assert "unconfirmed" in snapshot(app).values["flags"]
    assert snapshot(app).values.get("deadline") is None
    assert not app.get("download_button")


def test_live_sample_ui_uses_real_graph_and_blocks_pending_deadline():
    from eval.compare_providers import checked_fixture
    from eval.e2e_cases import FixtureSearch, fixture_source, scenarios

    _, expected = checked_fixture("notice_00")
    provider = FakeProvider([expected.model_dump_json(), '{"selected_ids":["E1"]}'], hosted=True)
    gateway = Gateway([provider])
    search = FixtureSearch(fixture_source(scenarios()[0]))
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.checkbox(key="consent").check().run()
    app.radio(key="entry_mode").set_value("live_sample").run()
    with (
        patch("core.llm.gateway.from_env", return_value=gateway),
        patch("knowledge.index_store.load_local_retriever", return_value=(search, [])),
        patch("knowledge.web.tavily.from_env", return_value=search),
    ):
        button(app, "Start review").click().run()
    clean_render(app)
    assert provider.temperatures == [0]
    assert snapshot(app).next == ("confirm",)
    confirm(app)
    case = CaseState.model_validate(snapshot(app).values)
    assert case.deadline and case.deadline.response_deadline is None and not case.deadline.synthetic
    assert case.rights and case.rights.citations
    assert len(provider.temperatures) == 2
    assert snapshot(app).next == ("approve",)
    assert not app.get("download_button")

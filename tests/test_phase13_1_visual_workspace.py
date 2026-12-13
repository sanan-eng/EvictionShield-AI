"""Presentation refresh regression tests: only actual events, escaped data, same gates."""

from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.visuals import (
    EVENT_LIMIT,
    agent_board,
    event_trace,
    notice_summary,
    record_event,
    workspace_steps,
)
from core.state import CaseState, Jurisdiction, NoticeFacts, RawInput

ROOT = Path(__file__).resolve().parents[1]


class MarkupText(HTMLParser):
    """Extract the visible data text without interpreting embedded markup."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def markup_text(markup: str) -> str:
    parser = MarkupText()
    parser.feed(markup)
    return " ".join(parser.parts)


def test_idle_and_active_agent_board():
    idle = agent_board(set(), (), started=False)
    assert idle.count('class="es-agent-status">Not started') == 6
    assert "0 of 6 stages reported updates" in idle
    active = agent_board({"document", "jurisdiction_agent"}, (), started=True, running=True)
    assert "2 of 6 stages reported updates" in active
    assert active.count('class="es-agent-status">Waiting') == 4
    assert 'class="es-agent-status">Not run' not in active


def test_terminal_escalation_is_not_all_agents_completed():
    board = agent_board(
        {"document", "jurisdiction_agent", "escalation"}, (), started=True, compact=True
    )
    assert "3 of 6 stages reported updates" in board
    assert board.count('class="es-agent-status">Ran') == 3
    assert board.count('class="es-agent-status">Not run') == 3
    assert "Legal aid" in board and "Preparation templates" in board


def test_gate_and_stage_labels_are_truthful():
    pause = workspace_steps(1)
    assert 'aria-current="step"' in pause
    assert "Confirm facts" in pause
    escalated = workspace_steps(3, escalated=True, confirmed=False)
    assert "Not confirmed" in escalated
    assert "Not run" in escalated
    assert escalated.count('aria-current="step"') == 1


def test_trace_allowlist_order_and_bound():
    events: list[str] = []
    for node in (
        "document",
        "jurisdiction_agent",
        "private-name",
        "confirm",
        "research",
        "planner",
    ):
        events = record_event(events, node)
    assert events == ["document", "jurisdiction_agent", "confirm", "research", "planner"]
    trace = event_trace(events)
    assert "private-name" not in trace
    assert trace.index("Document") < trace.index("Jurisdiction") < trace.index("confirmation")
    assert "Legal research" in trace and "Deadline &amp; plan" in trace
    for _ in range(EVENT_LIMIT + 20):
        events = record_event(events, "legal_aid_agent")
    assert len(events) == EVENT_LIMIT
    assert record_event(["unknown-data"], "document") == ["document"]


def test_notice_summary_escapes_user_content_and_keeps_missing_values():
    case = CaseState(
        raw_input=RawInput(),
        facts=NoticeFacts(
            notice_type="pay_or_quit", service_date=date(2030, 1, 1), amount_claimed="3000.00"
        ),
        jurisdiction=Jurisdiction(state="CA", city="<img src=x onerror=alert(1)>", confidence=1),
        facts_confirmed=True,
    )
    summary = notice_summary(case)
    assert "<img" not in summary
    assert "&lt;img" in summary
    assert "Confirmed notice details" in summary
    assert "$3,000.00" in summary
    assert "Jan 01, 2030" in summary
    assert "Reported notice details" in notice_summary(CaseState(raw_input=RawInput()))


def test_initial_page_renders_new_layout_and_keeps_consent_gate():
    app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=30).run()
    assert not app.exception
    rendered = "\n".join(node.value for node in app.markdown)
    assert "es-hero" in rendered
    assert "0 of 6 stages reported updates" in rendered
    assert "Start review" not in [button.label for button in app.button]
    assert not app.checkbox(key="consent").value


@pytest.mark.parametrize("scenario,expected", [("normal", "6 of 6"), ("summons", "3 of 6")])
def test_real_node_updates_drive_board_and_reset(scenario: str, expected: str):
    app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=30).run()
    app.checkbox(key="consent").check().run()
    app.radio(key="entry_mode").set_value("offline").run()
    app.selectbox[0].set_value(scenario).run()
    next(button for button in app.button if button.label == "Start review").click().run()
    app._run()
    assert not app.exception
    assert app.session_state.activity_events[:2] == ["document", "jurisdiction_agent"]
    rendered = "\n".join(node.value for node in app.markdown)
    assert "2 of 6 stages reported updates" in rendered
    assert "Fact confirmation submitted" not in rendered
    next(check for check in app.checkbox if check.label.startswith("I checked")).check()
    next(button for button in app.button if button.label == "Confirm and continue").click().run()
    app._run()
    assert not app.exception
    rendered = "\n".join(node.value for node in app.markdown)
    # Aid can run after draft approval in a normal branch; the offline graph
    # prioritizes referrals first only when an urgent/uncertain result requires it.
    if scenario == "normal":
        next(button for button in app.button if button.label == "Skip templates").click().run()
        app._run()
        rendered = "\n".join(node.value for node in app.markdown)
    assert expected + " stages reported updates" in rendered
    assert "Fact confirmation submitted" in rendered
    assert any(tab.label == "Agent activity" for tab in app.tabs)
    assert "Confirmed notice details" in rendered
    assert "graph" in app.session_state
    next(button for button in app.button if button.label == "Delete session and saved copy").click()
    app.run()
    app._run()
    assert not app.exception
    assert "activity_events" not in app.session_state
    assert "completed_nodes" not in app.session_state


def test_theme_is_local_and_has_responsive_and_focus_rules():
    css = (ROOT / "app" / "styles.css").read_text(encoding="utf-8")
    assert "@media (max-width: 640px)" in css
    assert ":focus-visible" in css
    assert "prefers-reduced-motion" in css
    assert "@import" not in css
    assert "url(http" not in css

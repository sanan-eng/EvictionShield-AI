"""Accessible, escaped HTML for the presentation layer only."""

from dataclasses import dataclass
from html import escape

from app.presentation import AGENTS, NODE_LABELS, NOTICE_LABELS, agent_statuses
from core.state import CaseState

AGENT_DESCRIPTIONS = {
    "Document": "Notice details",
    "Jurisdiction": "Rental location",
    "Legal research": "Sources & rights",
    "Deadline & plan": "Rule checks & next steps",
    "Legal aid": "Relevant referrals",
    "Preparation templates": "Editable documents",
}
EVENT_LABELS = {
    **NODE_LABELS,
    "confirm": "Fact confirmation submitted",
    "approve": "Template review submitted",
}
EVENT_LIMIT = 40


@dataclass(frozen=True)
class Step:
    """Workspace navigation state, not a claim of legal approval."""

    label: str
    state: str
    detail: str


def workspace_steps(stage: int, *, escalated: bool = False, confirmed: bool = True) -> str:
    """Render the actual workspace stage; interrupted paths do not look completed."""
    labels = ("Start", "Confirm facts", "Review plan", "Next steps")
    steps = []
    for i, label in enumerate(labels):
        if stage == i:
            state, detail = "active", "Current"
        elif i < stage:
            state, detail = "done", "Complete"
        else:
            state, detail = "waiting", "Next"
        if stage >= 2 and i == 1 and not confirmed:
            state, detail = "skipped", "Not confirmed"
        if stage == 3 and i == 2 and escalated:
            state, detail = "skipped", "Not run"
        steps.append(Step(label, state, detail))
    items = []
    for step in steps:
        current = ' aria-current="step"' if step.state == "active" else ""
        items.append(
            f'<li class="es-step {step.state}"{current}>'
            f'<span class="es-step-dot" aria-hidden="true"></span>'
            f'<span class="es-step-copy"><strong>{escape(step.label)}</strong>'
            f"<small>{escape(step.detail)}</small></span></li>"
        )
    return '<ol class="es-steps" aria-label="Review stages">' + "".join(items) + "</ol>"


def agent_board(
    completed: set[str],
    pending: tuple[str, ...],
    *,
    started: bool,
    running: bool = False,
    compact: bool = False,
) -> str:
    """Reflect known node updates. No fake progress or inferred execution start times."""
    statuses = agent_statuses(
        completed, pending if not running else ("processing",), started=started
    )
    ran = sum(status == "Ran" for _, status in statuses)
    rows = []
    for title, status in statuses:
        if not started and not running:
            status = "Not started"
        tone = {"Ran": "ran", "Not run": "skipped", "Waiting": "waiting", "Not started": "waiting"}[
            status
        ]
        rows.append(
            f'<li class="es-agent {tone}">'
            '<span class="es-agent-dot" aria-hidden="true"></span>'
            '<div class="es-agent-copy">'
            f"<strong>{escape(title)}</strong><small>{escape(AGENT_DESCRIPTIONS[title])}</small>"
            f'</div><span class="es-agent-status">{escape(status)}</span></li>'
        )
    css_class = "es-agent-board compact" if compact else "es-agent-board"
    count = f"{ran} of {len(AGENTS)} stages reported updates"
    return (
        f'<section class="{css_class}" aria-label="Agent activity">'
        '<div class="es-activity-head"><strong>Agent activity</strong>'
        f"<small>{escape(count)}</small></div>"
        f'<ul class="es-agent-grid">{"".join(rows)}</ul></section>'
    )


def record_event(events: list[str], node: str) -> list[str]:
    """Keep an ordered, bounded trace of allowlisted graph node names only."""
    safe = [event for event in events if event in EVENT_LABELS]
    if node in EVENT_LABELS:
        safe.append(node)
    return safe[-EVENT_LIMIT:]


def event_trace(events: list[str]) -> str:
    """Render observed event order; an update is not proof of a successful legal outcome."""
    items = [
        f'<li><span class="es-trace-dot" aria-hidden="true"></span>'
        f"{escape(EVENT_LABELS[node])}</li>"
        for node in events[-EVENT_LIMIT:]
        if node in EVENT_LABELS
    ]
    if not items:
        return '<p class="es-event-empty">No graph updates yet.</p>'
    return '<ol class="es-trace" aria-label="Observed graph updates">' + "".join(items) + "</ol>"


def notice_summary(case: CaseState) -> str:
    """Present key notice facts as escaped data, without interpreting them as legal conclusions."""
    facts = case.facts
    location = case.jurisdiction
    state = location.state if location and location.state != "ZZ" else ""
    city = location.city if location else None
    place = ", ".join(part for part in (city, state) if part) or "Not provided"
    amount = (
        f"${facts.amount_claimed:,.2f}"
        if facts and facts.amount_claimed is not None
        else ("Not provided")
    )
    values = (
        (
            "Notice type",
            NOTICE_LABELS.get(facts.notice_type, "Not sure") if facts else "Not provided",
        ),
        (
            "Date received",
            facts.service_date.strftime("%b %d, %Y")
            if facts and facts.service_date
            else "Not provided",
        ),
        ("Claimed amount (USD)", amount),
        ("Rental location", place),
    )
    rows = "".join(
        f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>" for label, value in values
    )
    heading = "Confirmed notice details" if case.facts_confirmed else "Reported notice details"
    return (
        '<section class="es-notice-summary" aria-label="Notice summary">'
        f"<h3>{heading}</h3><dl>{rows}</dl></section>"
    )


HERO = """
<section class="es-hero" aria-labelledby="es-welcome-title">
  <div class="es-hero-content">
    <h1 id="es-welcome-title">Understand your eviction notice.<br>Find your next step.</h1>
    <p>Review the facts, explore cited legal sources, and prepare to seek the help you need.</p>
    <div class="es-hero-scope">California &amp; New York <span aria-hidden="true">·</span>
      Legal information &amp; navigation</div>
  </div>
  <div class="es-hero-journey" aria-label="What your review includes">
    <strong>What your review includes</strong>
    <ol>
      <li><span class="es-journey-dot">1</span><div><b>Read your notice</b>
        <small>Dates, parties and location</small></div></li>
      <li><span class="es-journey-dot">2</span><div><b>Check the rules</b>
        <small>Source-backed information</small></div></li>
      <li><span class="es-journey-dot">3</span><div><b>Prepare next steps</b>
        <small>Checklist, templates and referrals</small></div></li>
    </ol>
  </div>
</section>
"""

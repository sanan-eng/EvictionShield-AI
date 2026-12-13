"""In-memory synthetic workflow with explicit human gates."""

from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import interrupt

from core.agents.aid import aid
from core.agents.court_research import COURT_STEPS, court_research, court_research_allowed
from core.agents.demo_planner import planner as demo_planner
from core.agents.document import document
from core.agents.drafting import drafting, validate_draft_body
from core.agents.jurisdiction import jurisdiction
from core.agents.planner import planner
from core.agents.research import Search, research
from core.llm.gateway import Gateway
from core.state import ActionPlan, CaseState, DeadlineInputs, Draft, Jurisdiction, NoticeFacts


def confirm(state: CaseState) -> dict[str, Any]:
    """Pause for explicit confirmation and optional corrected facts."""
    assert state.facts is not None and state.jurisdiction is not None
    low = (
        any(
            state.facts.confidence.get(k, 0) < 0.8
            for k in ("notice_type", "service_date", "delivery_method")
        )
        or state.jurisdiction.confidence < 0.8
    )
    answer = interrupt(
        {
            "gate": "facts",
            "low_confidence": low,
            "unknown": state.facts.notice_type == "unknown",
            "facts": state.facts.model_dump(mode="json"),
            "jurisdiction": state.jurisdiction.model_dump(mode="json"),
            "deadline_inputs": state.deadline_inputs.model_dump(mode="json"),
        }
    )
    facts = (
        NoticeFacts.model_validate(answer.get("facts", state.facts))
        if isinstance(answer, dict)
        else state.facts
    )
    location = (
        Jurisdiction.model_validate(answer.get("jurisdiction", state.jurisdiction))
        if isinstance(answer, dict)
        else state.jurisdiction
    )
    accepted = isinstance(answer, dict) and answer.get("confirmed") is True
    flags = ["low_confidence"] if low else []
    if not accepted:
        flags.append("facts_unconfirmed")
    deadline_inputs = (
        DeadlineInputs.model_validate(
            answer.get(
                "deadline_inputs",
                state.deadline_inputs.model_copy(update={"applicability_confirmed": False}),
            )
        )
        if accepted and isinstance(answer, dict)
        else DeadlineInputs()
    )
    if not accepted and isinstance(answer, dict) and answer.get("court_papers_reported") is True:
        deadline_inputs = DeadlineInputs(review_answers={"court_papers_received": "yes"})
    return {
        "facts": facts,
        "jurisdiction": location,
        "facts_confirmed": accepted,
        "deadline_inputs": deadline_inputs,
        "flags": flags,
    }


def route(state: CaseState) -> str:
    """Route unsafe or unsupported cases directly to referrals."""
    assert state.facts is not None and state.jurisdiction is not None
    if (
        state.facts.notice_type == "petition_summons"
        or state.deadline_inputs.review_answers.get("court_papers_received") == "yes"
    ):
        return "summons"
    if state.facts.notice_type == "unknown":
        return "unknown"
    if not (
        Path(__file__).resolve().parents[1] / "rules" / state.jurisdiction.state.lower()
    ).is_dir():
        return "unsupported"
    if (
        not state.facts_confirmed
        or state.facts.service_date is None
        or state.facts.delivery_method == "unknown"
        or state.jurisdiction.confidence < 0.8
        or "CONFIRM_LOCATION" in state.jurisdiction.local_rules_flags
    ):
        return "unconfirmed"
    return "research"


def escalation(state: CaseState) -> dict[str, Any]:
    """Record why the normal workflow stopped."""
    reason = route(state)
    return {
        "flags": [*state.flags, reason],
        "aid": aid(state.model_copy(update={"flags": [*state.flags, reason]}))["aid"],
        "deadline": None,
        "drafts": [],
        "rights": None,
        "action_plan": ActionPlan(
            steps=list(COURT_STEPS)
            if reason == "summons"
            else [
                {
                    "summons": "Contact qualified legal aid immediately.",
                    "unsupported": "Unsupported jurisdiction; seek local legal assistance.",
                    "unknown": "Unknown notice type; seek legal assistance.",
                    "unconfirmed": "Confirm missing facts before proceeding.",
                }[reason]
            ]
        ),
    }


def urgency(state: CaseState) -> dict[str, Any]:
    """Prioritize referrals before drafting when urgent."""
    return {"flags": [*state.flags, "urgent"], "aid": aid(state)["aid"]}


def after_parallel(state: CaseState) -> str:
    """Show referrals before optional preparation when a date is unavailable."""
    if not state.deadline or state.deadline.response_deadline is None:
        return "aid_first"
    return "urgent" if state.deadline.urgent else "drafting"


def after_drafting(state: CaseState) -> str:
    """Do not interrupt for approval if there are no templates to approve."""
    return "approve" if state.drafts else "aid"


def approve(state: CaseState) -> dict[str, Any]:
    """Only explicit approval marks drafts approved."""
    answer = interrupt({"gate": "draft", "drafts": [d.model_dump() for d in state.drafts]})
    approved = answer is True or (isinstance(answer, dict) and answer.get("approved") is True)
    drafts = state.drafts
    if approved and isinstance(answer, dict):
        edits = [Draft.model_validate(d) for d in answer.get("drafts", [])]
        if len(edits) != len(drafts):
            raise ValueError("Draft count changed")
        drafts = [
            original.model_copy(update={"body": validate_draft_body(edit.body)})
            for original, edit in zip(drafts, edits, strict=True)
        ]
    if approved:
        for draft in drafts:
            validate_draft_body(draft.body)
    return {"drafts": [d.model_copy(update={"approved": approved}) for d in drafts]}


def fork(state: CaseState) -> dict[str, Any]:
    """Start parallel work with a nonempty state update."""
    return {"facts_confirmed": state.facts_confirmed}


def join(state: CaseState) -> dict[str, Any]:
    """Join parallel work without conflicting writes."""
    return {"flags": state.flags}


def supplied_facts(state: CaseState) -> dict[str, Any]:
    """Accept locally extracted facts from the document service."""
    if state.facts is None:
        raise ValueError("Extract notice facts before starting real workflow")
    return {"facts": state.facts}


def supplied_location(state: CaseState) -> dict[str, Any]:
    """Accept locally resolved jurisdiction for confirmation."""
    if state.jurisdiction is None:
        raise ValueError("Resolve or supply jurisdiction before starting real workflow")
    return {"jurisdiction": state.jurisdiction}


def build_graph(
    *, demo: bool = True, retriever: Search | None = None, gateway: Gateway | None = None
) -> CompiledStateGraph:
    """Create an isolated graph and in-memory checkpointer."""
    graph = StateGraph(CaseState)
    for name, node in [
        ("document", document if demo else supplied_facts),
        ("jurisdiction_agent", jurisdiction if demo else supplied_location),
        ("confirm", confirm),
        ("research", lambda state: research(state, retriever, gateway)),
        ("planner", demo_planner if demo else planner),
        ("escalation", escalation),
        ("court_research", lambda state: court_research(state, retriever)),
        ("urgent", urgency),
        ("aid_before_draft", aid),
        ("drafting", lambda state: drafting(state, demo=demo)),
        ("approve", approve),
        ("legal_aid_agent", aid),
    ]:
        graph.add_node(name, node)
    graph.add_node("fork", fork)
    graph.add_node("join", join)
    graph.add_edge(START, "document")
    graph.add_edge("document", "jurisdiction_agent")
    graph.add_edge("jurisdiction_agent", "confirm")
    graph.add_conditional_edges(
        "confirm",
        route,
        {
            "research": "fork",
            "unknown": "escalation",
            "summons": "escalation",
            "unsupported": "escalation",
            "unconfirmed": "escalation",
        },
    )
    graph.add_edge("fork", "research")
    graph.add_edge("fork", "planner")
    graph.add_edge(["research", "planner"], "join")
    graph.add_conditional_edges(
        "join",
        after_parallel,
        {
            "urgent": "urgent",
            "drafting": "drafting",
            "aid_first": "aid_before_draft",
        },
    )
    graph.add_edge("urgent", "drafting")
    graph.add_edge("aid_before_draft", "drafting")
    graph.add_conditional_edges(
        "drafting",
        after_drafting,
        {
            "approve": "approve",
            "aid": "legal_aid_agent",
        },
    )
    graph.add_edge("approve", "legal_aid_agent")
    graph.add_edge("legal_aid_agent", END)
    graph.add_conditional_edges(
        "escalation",
        lambda state: "court_research" if not demo and court_research_allowed(state) else "end",
        {"court_research": "court_research", "end": END},
    )
    graph.add_edge("court_research", END)
    return graph.compile(checkpointer=MemorySaver())

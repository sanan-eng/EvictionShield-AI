import pytest
from langgraph.types import Command

from core.graph import build_graph
from core.state import CaseState, RawInput


@pytest.mark.parametrize(
    "scenario,flag",
    [("unknown", "unknown"), ("summons", "summons"), ("unsupported", "unsupported")],
)
def test_escalation(scenario, flag):
    graph = build_graph()
    config = {"configurable": {"thread_id": scenario}}
    graph.invoke(CaseState(raw_input=RawInput(scenario=scenario)).model_dump(), config)
    result = graph.invoke(Command(resume={"confirmed": True}), config)
    assert flag in result["flags"]
    assert result["aid"] and not result["drafts"] and result.get("deadline") is None


@pytest.mark.parametrize("scenario", ["normal", "low_confidence", "urgent", "ny"])
def test_resume(scenario):
    graph = build_graph()
    config = {"configurable": {"thread_id": scenario}}
    graph.invoke(CaseState(raw_input=RawInput(scenario=scenario)).model_dump(), config)
    snapshot = graph.get_state(config)
    assert snapshot.next == ("confirm",)
    assert snapshot.values.get("deadline") is None
    result = graph.invoke(Command(resume={"confirmed": True}), config)
    assert graph.get_state(config).next == ("approve",)
    assert not result["drafts"][0].approved
    if scenario == "urgent":
        assert "urgent" in result["flags"] and result["aid"]
    if scenario == "low_confidence":
        assert "low_confidence" in result["flags"]
    result = graph.invoke(Command(resume=True), config)
    assert result["drafts"][0].approved and result["aid"]
    assert not graph.get_state(config).next


def test_rejected_facts():
    graph = build_graph()
    config = {"configurable": {"thread_id": "reject"}}
    graph.invoke(CaseState(raw_input=RawInput()).model_dump(), config)
    result = graph.invoke(Command(resume={"confirmed": False}), config)
    assert result.get("deadline") is None and not result["drafts"]


def test_rejected_draft():
    graph = build_graph()
    config = {"configurable": {"thread_id": "reject"}}
    graph.invoke(CaseState(raw_input=RawInput()).model_dump(), config)
    graph.invoke(Command(resume={"confirmed": True}), config)
    result = graph.invoke(Command(resume=False), config)
    assert not result["drafts"][0].approved

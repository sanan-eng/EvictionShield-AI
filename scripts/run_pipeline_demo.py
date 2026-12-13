"""Run the synthetic workflow with scripted human responses."""

from langgraph.types import Command

from core.graph import build_graph
from core.state import CaseState, RawInput


def main() -> None:
    """Demonstrate both pauses and resumes without external services."""
    graph = build_graph()
    config = {"configurable": {"thread_id": "demo"}}
    graph.invoke(CaseState(raw_input=RawInput()).model_dump(), config)
    print("Paused for facts:", graph.get_state(config).next)
    graph.invoke(Command(resume={"confirmed": True}), config)
    print("Paused for draft:", graph.get_state(config).next)
    result = graph.invoke(Command(resume=True), config)
    print(CaseState.model_validate(result).model_dump_json(indent=2))


if __name__ == "__main__":
    main()

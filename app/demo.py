"""Replay bundled synthetic structured responses without network access."""

from pathlib import Path

from core.llm.gateway import Gateway
from core.llm.providers.fake import FakeProvider
from core.state import NoticeFacts


def replay_facts() -> NoticeFacts:
    """Replay a recorded-format synthetic response through the gateway."""
    payload = (Path(__file__).parent / "demo_data" / "facts.json").read_text(encoding="utf-8")
    return Gateway([FakeProvider([payload])]).complete(
        "Replay synthetic facts", NoticeFacts, extraction=True
    )

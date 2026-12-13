from datetime import date

import pytest

from core.llm.exceptions import LLMError
from core.llm.gateway import Gateway
from core.llm.providers.fake import FakeProvider
from core.state import NoticeFacts
from knowledge.schema import Chunk


def test_no_pii_in_gateway_logs(capsys, caplog, monkeypatch):
    monkeypatch.setenv("LANGFUSE_ENABLED", "false")
    marker = "private-person@example.test"
    with pytest.raises(LLMError) as exc:
        Gateway([FakeProvider([marker])], attempts=1).complete(marker, NoticeFacts)
    captured = capsys.readouterr()
    assert marker not in captured.out + captured.err + caplog.text + str(exc.value)


def test_pending_chunk_blocked():
    with pytest.raises(ValueError):
        Chunk(
            chunk_id="a",
            text="TODO_VERIFY",
            state="CA",
            source_url="https://example.test",
            section="fixture",
            authority_level="court",
            topic_tags=[],
            retrieved_date=date(2030, 1, 1),
        )

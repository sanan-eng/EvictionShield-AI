import pytest
from pydantic import BaseModel

from core.llm import Gateway
from core.llm.cache import Cache
from core.llm.exceptions import LLMError, RateLimitError
from core.llm.providers.fake import FakeProvider


class Reply(BaseModel):
    message: str


def test_repair_retry_and_extraction():
    p = FakeProvider(["bad", '```json\n{"message":"ok"}\n```'])
    assert Gateway([p]).complete("fixture", Reply, extraction=True, temperature=1).message == "ok"
    assert p.temperatures == [0, 0]


def test_backoff_fallback():
    waits = []
    p = FakeProvider([RateLimitError(), RateLimitError()])
    q = FakeProvider(['{"message":"ok"}'])
    assert (
        Gateway([p, q], attempts=2, sleep=waits.append).complete("fixture", Reply).message == "ok"
    )
    assert waits == [1]


def test_hosted_block():
    p = FakeProvider(['{"message":"ok"}'], hosted=True)
    with pytest.raises(LLMError):
        Gateway([p]).complete("private", Reply)
    assert not p.temperatures


def test_cache_public_only():
    cache = Cache()
    try:
        p = FakeProvider(['{"message":"ok"}'])
        g = Gateway([p], cache=cache)
        for _ in range(2):
            assert g.complete("fixture", Reply, public_synthetic=True).message == "ok"
        assert len(p.temperatures) == 1
        with pytest.raises(LLMError):
            g.complete("fixture", Reply)
    finally:
        cache.close()

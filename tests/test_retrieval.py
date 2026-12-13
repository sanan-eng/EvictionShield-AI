"""Synthetic nonlegal retrieval fixtures."""

from datetime import date

import numpy as np
import pytest

from knowledge.ingest.chunk import chunk_sections
from knowledge.ingest.fetch import Fetcher
from knowledge.ingest.parse import parse
from knowledge.live_search import LiveSearch
from knowledge.retrieve import Retriever, rrf
from knowledge.schema import Chunk, Source


class FakeTokenizer:
    def encode(self, text, **kwargs):
        return text.split()

    def decode(self, ids, **kwargs):
        return " ".join(ids)


class FakeEmbedder:
    def encode(self, texts):
        return np.array([[1.0, 0.0] for _ in texts], dtype=np.float32)


def fixture(state="CA", topic="fruit"):
    return Chunk(
        chunk_id=state + topic,
        text="TEST ONLY apple pear",
        state=state,
        source_url="https://example.test/fixture",
        section="Fruit",
        authority_level="court",
        topic_tags=[topic],
        retrieved_date=date(2030, 1, 1),
        synthetic=True,
    )


def test_sections_and_overlap():
    sections = parse(b"<h1>Fruit</h1><p>apple pear</p><script>bad</script><h2>Other</h2>banana")
    assert sections == [("Fruit", "apple pear"), ("Other", "banana")]
    source = Source(url="https://example.test", authority_level="court", topic_tags=["fruit"])
    chunks = chunk_sections(
        [("Fruit", " ".join(map(str, range(650))))], source, "CA", FakeTokenizer(), date.today()
    )
    assert len(chunks) == 2
    assert chunks[0].text.split()[-60:] == chunks[1].text.split()[:60]
    assert chunks[0].chunk_id != chunks[1].chunk_id


def test_filter_and_rerank():
    def rank(query, chunks, vectors, embedder):
        assert len(chunks) == 1 and chunks[0].state == "CA"
        return [0]

    r = Retriever(
        [fixture(), fixture("NY"), fixture("CA", "other")],
        np.ones((3, 2)),
        FakeEmbedder(),
        ranker=rank,
        reranker=lambda q, c: c,
    )
    assert r.search("apple", "CA", {"fruit"}, rerank=True) == [fixture()]
    assert r.search("apple", "TX") == []
    assert rrf([[0, 1], [1, 2]])[0] == 1


def test_live_allowlist():
    live = LiveSearch(
        lambda q: [
            ("https://example.test/a", "TEST ONLY"),
            ("https://example.test.evil.test", "bad"),
        ],
        {"example.test"},
    )
    r = Retriever([], np.empty((0, 2)), FakeEmbedder(), live=live)
    assert r.search("apple", "CA") == []
    assert r.search("apple", "CA", allow_live=True)[0].authority_level == "live_unverified"
    assert len(live("apple", "CA")) == 1


def test_robots(monkeypatch):
    f = Fetcher({"example.test"})
    calls = []

    def read(url, delay):
        calls.append(url)
        return b"User-agent: *\nDisallow: /blocked" if url.endswith("robots.txt") else b"ok"

    monkeypatch.setattr(f, "_read", read)
    with pytest.raises(PermissionError):
        f.fetch("https://example.test/blocked")
    assert f.fetch("https://example.test/allowed") == b"ok"
    assert len(calls) == 2


def test_real_hybrid():
    pytest.importorskip("faiss")
    pytest.importorskip("rank_bm25")
    r = Retriever(
        [fixture(), fixture("CA", "other")],
        np.array([[1, 0], [0, 1]], dtype=np.float32),
        FakeEmbedder(),
    )
    assert r.search("apple", "CA")[0].chunk_id == fixture().chunk_id

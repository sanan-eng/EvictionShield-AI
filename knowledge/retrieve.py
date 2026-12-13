"""Metadata-first hybrid retrieval with injectable ranking backends."""

import re
from collections.abc import Callable
from typing import Protocol, runtime_checkable

import numpy as np

from knowledge.schema import Chunk
from knowledge.web.passages import COURT_QUERY, COURT_TOPIC, TOPICS, relevance


class Embedder(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray: ...


@runtime_checkable
class CaseSearch(Protocol):
    """Case-aware retrieval; geography stays inside the local index."""

    def search_for_case(
        self,
        query: str,
        state: str,
        topics: set[str] | None = None,
        *,
        county: str | None = None,
        city: str | None = None,
    ) -> list[Chunk]: ...


@runtime_checkable
class CourtSearch(Protocol):
    """Court-stage retrieval distinct from the pre-court query path."""

    def search_for_court(
        self,
        state: str,
        *,
        county: str | None = None,
        city: str | None = None,
    ) -> list[Chunk]: ...


def tokens(text: str) -> list[str]:
    """Normalize lexical terms."""
    return re.findall(r"\w+", text.lower())


def _place(value: str | None, *, county: bool = False) -> str:
    normalized = " ".join((value or "").casefold().split())
    return normalized.removesuffix(" county") if county else normalized


def case_matches(
    chunk: Chunk,
    state: str,
    topics: set[str] | None,
    *,
    county: str | None = None,
    city: str | None = None,
) -> bool:
    """Reject synthetic, wrong-stage/audience and unmatched local jurisdictions."""
    if (
        chunk.synthetic
        or chunk.state != state
        or (topics and not topics.intersection(chunk.topic_tags))
    ):
        return False
    if chunk.audience == "landlord" or chunk.stage == "court":
        return False
    if chunk.source_id and (
        chunk.audience not in {"tenant", "general"} or chunk.stage not in {"pre_court", "general"}
    ):
        return False
    if chunk.county and _place(chunk.county, county=True) != _place(county, county=True):
        return False
    if chunk.city and _place(chunk.city) != _place(city):
        return False
    return True


def court_case_matches(
    chunk: Chunk,
    state: str,
    *,
    county: str | None = None,
    city: str | None = None,
) -> bool:
    """Require an explicitly tagged tenant court section and matching local scope."""
    return bool(
        not chunk.synthetic
        and chunk.state == state
        and chunk.source_id
        and chunk.source_url.scheme == "https"
        and COURT_TOPIC in chunk.topic_tags
        and chunk.audience in {"tenant", "general"}
        and chunk.stage == "court"
        and (not chunk.county or _place(chunk.county, county=True) == _place(county, county=True))
        and (
            not chunk.county_allowlist
            or _place(county, county=True)
            in {_place(value, county=True) for value in chunk.county_allowlist}
        )
        and (
            not chunk.excluded_cities
            or _place(city)
            and _place(city) not in {_place(value) for value in chunk.excluded_cities}
        )
        and (
            not chunk.city
            or _place(city)
            in {_place(chunk.city), *(_place(alias) for alias in chunk.city_aliases)}
        )
    )


def rrf(rankings: list[list[int]], constant: int = 60) -> list[int]:
    """Fuse ranks, with deterministic ties."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0) + 1 / (constant + rank)
    return sorted(scores, key=lambda i: (-scores[i], i))


def hybrid(query: str, chunks: list[Chunk], vectors: np.ndarray, embedder: Embedder) -> list[int]:
    """FAISS cosine and BM25 rankings over the metadata-filtered local subset."""
    import faiss
    from rank_bm25 import BM25Okapi

    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(np.ascontiguousarray(vectors, dtype=np.float32))
    q = np.asarray(embedder.encode([query]), dtype=np.float32)
    if q.shape != (1, vectors.shape[1]) or not np.isfinite(q).all():
        raise ValueError("Invalid query embedding")
    _, ids = index.search(q, min(50, len(chunks)))
    corpus = [tokens(f"{c.section} {c.text}") for c in chunks]
    bm = BM25Okapi(corpus)
    scores = bm.get_scores(tokens(query))
    lexical = sorted(range(len(chunks)), key=lambda i: (-scores[i], i))[:50]
    return rrf([ids[0].tolist(), lexical])


class Retriever:
    """Search precomputed embeddings; filter metadata before ranking."""

    def __init__(
        self,
        chunks: list[Chunk],
        vectors: np.ndarray,
        embedder: Embedder,
        ranker: Callable = hybrid,
        reranker: Callable | None = None,
        live: Callable | None = None,
    ) -> None:
        if len(chunks) != len(vectors) or vectors.ndim != 2:
            raise ValueError("Index metadata mismatch")
        self.chunks, self.vectors, self.embedder = chunks, vectors, embedder
        self.ranker, self.reranker, self.live = ranker, reranker, live

    def _rank(self, query: str, ids: list[int], k: int, rerank: bool) -> list[Chunk]:
        if not ids:
            return []
        subset = [self.chunks[i] for i in ids]
        ranked = [subset[i] for i in self.ranker(query, subset, self.vectors[ids], self.embedder)]
        if rerank:
            if self.reranker is None:
                raise ValueError("Reranker not configured")
            ranked = self.reranker(query, ranked[:20])
        return ranked[:k]

    def search(
        self,
        query: str,
        state: str,
        topics: set[str] | None = None,
        authorities: set[str] | None = None,
        k: int = 5,
        rerank: bool = False,
        allow_live: bool = False,
    ) -> list[Chunk]:
        """Generic public index query, retained for existing tests and tooling."""
        if k < 1 or not query.strip():
            raise ValueError("Invalid search request")
        ids = [
            i
            for i, c in enumerate(self.chunks)
            if c.state == state
            and (not topics or topics.intersection(c.topic_tags))
            and (not authorities or c.authority_level in authorities)
        ]
        if not ids and allow_live and self.live:
            return self.live(query, state)[:k]
        return self._rank(query, ids, k, rerank)

    def search_for_case(
        self,
        query: str,
        state: str,
        topics: set[str] | None = None,
        *,
        county: str | None = None,
        city: str | None = None,
    ) -> list[Chunk]:
        """Tenant pre-court research: matching state, topic, audience and geography."""
        if query not in TOPICS:
            return []
        ids = [
            i
            for i, c in enumerate(self.chunks)
            if case_matches(c, state, topics or {query}, county=county, city=city)
            and c.authority_level != "live_unverified"
            and relevance(f"{c.section} {c.text}", query) >= 3
        ]
        return self._rank(f"{TOPICS[query]} tenant notice", ids, 8, False)

    def search_for_court(
        self,
        state: str,
        *,
        county: str | None = None,
        city: str | None = None,
    ) -> list[Chunk]:
        """Rank court-only evidence without using any private facts in the query."""
        ids = [
            i
            for i, c in enumerate(self.chunks)
            if court_case_matches(c, state, county=county, city=city)
            and c.authority_level != "live_unverified"
            and relevance(f"{c.section} {c.text}", COURT_TOPIC) >= 3
        ]
        return self._rank(COURT_QUERY, ids, 8, False)

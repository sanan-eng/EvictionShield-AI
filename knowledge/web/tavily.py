"""Bounded public legal search and optional extraction; never send case text."""

import json
import os
import re
from collections.abc import Callable
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from knowledge.court_sources import court_sources
from knowledge.ingest.chunk import section_stage, section_topics
from knowledge.ingest.fetch import NoRedirect
from knowledge.retrieve import CaseSearch, CourtSearch, case_matches, court_case_matches
from knowledge.schema import Chunk
from knowledge.web.passages import COURT_TOPIC, TOPICS, passages, relevance

ROOT = Path(__file__).resolve().parents[2]
Transport = Callable[[str, dict[str, Any]], dict[str, Any]]


class Policy(BaseModel):
    """State-specific public source allowlist."""

    model_config = ConfigDict(extra="forbid")
    state_name: str
    domains: list[str]
    exclude_path_patterns: list[str] = Field(default_factory=list)


class Search(Protocol):
    def search(self, query: str, state: str, topics: set[str] | None = None) -> list[Chunk]: ...


def _post(endpoint: str, key: str, body: dict[str, Any]) -> dict[str, Any]:
    req = Request(
        f"https://api.tavily.com/{endpoint}",
        json.dumps(body).encode(),
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with build_opener(NoRedirect()).open(req, timeout=30) as response:
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Tavily response too large")
        data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Invalid Tavily response")
    return data


def request_search(key: str, body: dict[str, Any]) -> dict[str, Any]:
    """Perform a single bounded search request; do not log bodies."""
    return _post("search", key, body)


def request_extract(key: str, body: dict[str, Any]) -> dict[str, Any]:
    """Perform a single bounded extraction request."""
    return _post("extract", key, body)


def _allowed(url: str, policy: Policy) -> bool:
    if len(url) > 2048 or any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url:
        return False
    try:
        p = urlsplit(url)
        return (
            p.scheme == "https"
            and p.hostname in policy.domains
            and not p.username
            and not p.password
            and p.port in (None, 443)
            and not p.fragment
            and not any(
                re.search(pattern, p.path, re.I) for pattern in policy.exclude_path_patterns
            )
        )
    except ValueError:
        return False


def _items(response: dict[str, Any]) -> list[dict[str, Any]]:
    items = response.get("results")
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def _chunk(url: str, text: str, section: str, state: str, query: str) -> Chunk | None:
    try:
        return Chunk(
            chunk_id=sha256(f"{state}|{url}|{section}|{text}".encode()).hexdigest(),
            text=text,
            state=state,
            source_url=url,
            section=section,
            authority_level="live_unverified",
            topic_tags=[query],
            retrieved_date=date.today(),
        )
    except ValidationError:
        return None


class TavilySearch:
    """One search and at most one extract batch per instance, cached only in memory."""

    def __init__(
        self,
        key: str,
        transport: Transport = request_search,
        root: Path = ROOT,
        *,
        extract_transport: Transport | None = None,
    ) -> None:
        self.key, self.transport, self.root = key, transport, root
        self.extract_transport = extract_transport
        self.used = False
        self.cache: dict[tuple[str, str], list[Chunk]] = {}

    def _extract(
        self, urls: list[str], policy: Policy, state: str, query: str
    ) -> dict[str, list[Chunk]]:
        if not urls or self.extract_transport is None:
            return {}
        try:
            response = self.extract_transport(
                self.key,
                {
                    "urls": urls[:3],
                    "extract_depth": "basic",
                    "format": "markdown",
                    "include_images": False,
                },
            )
        except (OSError, ValueError, TypeError):
            return {}
        extracted: dict[str, list[Chunk]] = {}
        for item in _items(response):
            url, raw = item.get("url"), item.get("raw_content")
            if (
                not isinstance(url, str)
                or url not in urls[:3]
                or not _allowed(url, policy)
                or not isinstance(raw, str)
                or url in extracted
            ):
                continue
            ranked = sorted(
                passages(raw, "Extracted page"),
                key=lambda p: relevance(" ".join(p), query),
                reverse=True,
            )
            result: list[Chunk] = []
            for section, text in ranked[:4]:
                if relevance(f"{section} {text}", query) <= 0:
                    continue
                chunk = _chunk(url, text, f"Tavily Extract — {section} (unverified)", state, query)
                if chunk is not None:
                    result.append(chunk)
            if result:
                extracted[url] = result
        return extracted

    def search(self, query: str, state: str, topics: set[str] | None = None) -> list[Chunk]:
        """Query only a fixed notice-type vocabulary and a configured state."""
        if (
            query not in TOPICS
            or len(state) != 2
            or not state.isascii()
            or not state.isupper()
            or not state.isalpha()
        ):
            return []
        cache_key = (state, query)
        if cache_key in self.cache:
            return list(self.cache[cache_key])
        if self.used:
            return []
        try:
            policy = Policy.model_validate(
                yaml.safe_load(
                    (self.root / "knowledge/sources" / state.lower() / "web.yaml").read_text(
                        encoding="utf-8"
                    )
                )
            )
            self.used = True
            response = self.transport(
                self.key,
                {
                    "query": f"{policy.state_name} eviction {TOPICS[query]} tenant self help",
                    "include_domains": policy.domains,
                    "search_depth": "basic",
                    "max_results": 5,
                    "include_answer": False,
                    "include_raw_content": False,
                    "auto_parameters": False,
                },
            )
            snippets: dict[str, str] = {}
            for item in _items(response)[:5]:
                url, text = item.get("url"), item.get("content")
                if (
                    isinstance(url, str)
                    and _allowed(url, policy)
                    and isinstance(text, str)
                    and text.strip()
                    and url not in snippets
                ):
                    snippets[url] = text[:3000]
            # Rank the accepted URLs without using any tenant details.
            urls = sorted(snippets, key=lambda u: relevance(snippets[u], query), reverse=True)
            extracted = self._extract(urls, policy, state, query)
            chunks: list[Chunk] = []
            for url in urls:
                if url in extracted:
                    chunks.extend(extracted[url])
                    continue
                chunk = _chunk(
                    url, snippets[url], "Tavily search excerpt (unverified)", state, query
                )
                if chunk is not None:
                    chunks.append(chunk)
            self.cache[cache_key] = chunks
            return list(chunks)
        except (OSError, ValueError, TypeError, re.error, yaml.YAMLError):
            return []

    def search_for_court(
        self,
        state: str,
        *,
        county: str | None = None,
        city: str | None = None,
    ) -> list[Chunk]:
        """One exact-URL extract batch; never search court papers or tenant details."""
        if self.used or self.extract_transport is None:
            return []
        sources = court_sources(state, county=county, city=city, root=self.root)
        if not sources:
            return []
        try:
            policy = Policy.model_validate(
                yaml.safe_load(
                    (self.root / "knowledge/sources" / state.lower() / "web.yaml").read_text(
                        encoding="utf-8"
                    )
                )
            )
            # Path exclusions apply to broad pre-court search. Court extraction is more
            # restrictive: exact enabled manifest URLs plus the same HTTPS/domain policy.
            court_policy = policy.model_copy(update={"exclude_path_patterns": []})
            by_url = {str(s.url): s for s in sources if _allowed(str(s.url), court_policy)}
            urls = list(by_url)[:3]
            if not urls:
                return []
            self.used = True
            response = self.extract_transport(
                self.key,
                {
                    "urls": urls,
                    "extract_depth": "basic",
                    "format": "markdown",
                    "include_images": False,
                },
            )
            chunks: list[Chunk] = []
            seen: set[str] = set()
            for item in _items(response)[:3]:
                url, raw = item.get("url"), item.get("raw_content")
                if (
                    not isinstance(url, str)
                    or url not in urls
                    or url in seen
                    or not isinstance(raw, str)
                ):
                    continue
                seen.add(url)
                source = by_url[url]
                for section, paragraph in passages(raw, "Extracted page"):
                    if (
                        COURT_TOPIC not in section_topics(source, section)
                        or section_stage(source, section) != "court"
                        or relevance(paragraph, COURT_TOPIC) < 3
                    ):
                        continue
                    # Match the same section constraints used for curated ingestion.
                    if not any(
                        COURT_TOPIC in rule.topic_tags
                        and re.search(rule.heading_pattern, section)
                        and (
                            not rule.required_text_pattern
                            or re.search(rule.required_text_pattern, paragraph)
                        )
                        for rule in source.sections
                    ):
                        continue
                    chunk = _chunk(
                        url,
                        paragraph,
                        f"Tavily Extract — {section} (unverified)",
                        state,
                        COURT_TOPIC,
                    )
                    if chunk is not None:
                        chunks.append(
                            Chunk.model_validate(
                                {
                                    **chunk.model_dump(),
                                    "source_id": source.source_id,
                                    "title": source.title,
                                    "audience": source.audience,
                                    "stage": "court",
                                    "county": source.county,
                                    "city": source.city,
                                    "city_aliases": source.city_aliases,
                                    "county_allowlist": source.county_allowlist,
                                    "excluded_cities": source.excluded_cities,
                                }
                            )
                        )
                    if len(chunks) >= 12:
                        return chunks
            return chunks
        except (OSError, ValueError, TypeError, re.error, yaml.YAMLError):
            return []


class HybridSearch:
    """Prefer curated results (legal review pending); live fallback when empty."""

    def __init__(self, local: Search | None, live: Search | None) -> None:
        self.local, self.live = local, live

    def search(self, query: str, state: str, topics: set[str] | None = None) -> list[Chunk]:
        """Keep curated and live sources separate."""
        if self.local is not None:
            chunks = self.local.search(query, state, topics)
            curated = [
                c
                for c in chunks
                if not c.synthetic and c.state == state and c.authority_level != "live_unverified"
            ]
            if curated:
                return curated
        return self.live.search(query, state, topics) if self.live else []

    def search_for_case(
        self,
        query: str,
        state: str,
        topics: set[str] | None = None,
        *,
        county: str | None = None,
        city: str | None = None,
    ) -> list[Chunk]:
        """Filter locally by geography; the live query never sees those details."""
        if self.local is not None:
            try:
                if isinstance(self.local, CaseSearch):
                    chunks = self.local.search_for_case(
                        query, state, topics, county=county, city=city
                    )
                else:
                    chunks = self.local.search(query, state, topics)
                curated = [
                    c
                    for c in chunks
                    if c.authority_level != "live_unverified"
                    and case_matches(c, state, topics, county=county, city=city)
                ]
                if curated:
                    return curated
            except (ValueError, OSError, ImportError, RuntimeError):
                pass
        return self.live.search(query, state, topics) if self.live else []

    def search_for_court(
        self,
        state: str,
        *,
        county: str | None = None,
        city: str | None = None,
    ) -> list[Chunk]:
        """Use court-only curated evidence first, then exact-URL live extraction."""
        for backend in (self.local, self.live):
            if not isinstance(backend, CourtSearch):
                continue
            try:
                chunks = backend.search_for_court(state, county=county, city=city)
                matched = [
                    c
                    for c in chunks
                    if court_case_matches(c, state, county=county, city=city)
                    and (
                        (backend is self.local and c.authority_level != "live_unverified")
                        or (backend is self.live and c.authority_level == "live_unverified")
                    )
                ]
                if matched:
                    return matched
            except (OSError, ValueError, ImportError, RuntimeError, TypeError):
                continue
        return []


def from_env(local: Search | None) -> HybridSearch:
    """Enable web search and extraction only through explicit environment flags."""
    key = os.getenv("TAVILY_API_KEY", "")
    enabled = os.getenv("WEB_SEARCH_ENABLED", "false").lower() == "true"
    extract = os.getenv("WEB_EXTRACT_ENABLED", "false").lower() == "true"
    live = (
        TavilySearch(key, extract_transport=request_extract if extract else None)
        if enabled and key
        else None
    )
    return HybridSearch(local, live)

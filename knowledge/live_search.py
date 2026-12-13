"""Injected public search backend with strict result domain filtering."""

from collections.abc import Callable
from datetime import date
from hashlib import sha256
from urllib.parse import urlsplit

from knowledge.schema import Chunk


class LiveSearch:
    """Backend receives only public queries; results are never verified law."""

    def __init__(self, backend: Callable[[str], list[tuple[str, str]]], domains: set[str]):
        self.backend, self.domains = backend, domains

    def __call__(self, query: str, state: str) -> list[Chunk]:
        results = []
        for url, snippet in self.backend(query):
            p = urlsplit(url)
            if (
                p.scheme != "https"
                or p.hostname not in self.domains
                or p.username
                or p.password
                or p.port not in (None, 443)
            ):
                continue
            results.append(
                Chunk(
                    chunk_id=sha256((url + snippet).encode()).hexdigest(),
                    text=snippet,
                    state=state,
                    source_url=url,
                    section="Search snippet (unverified)",
                    authority_level="live_unverified",
                    topic_tags=[],
                    retrieved_date=date.today(),
                )
            )
        return results

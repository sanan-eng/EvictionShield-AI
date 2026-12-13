"""Bounded, integrity-checked public index artifacts (no pickle loading)."""

import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from knowledge.embeddings import BGE
from knowledge.ingest.chunk import section_stage, section_topics
from knowledge.retrieve import Retriever
from knowledge.schema import Chunk, load_manifest

MAX_CHUNKS = 5000
MAX_CORPUS_AGE_DAYS = 90  # Operational cache policy, not a legal rule.
MAX_ARTIFACT_BYTES = 100_000_000


class Catalog(BaseModel):
    """Commit marker for a coherent corpus generation."""

    model_config = ConfigDict(extra="forbid")
    format_version: int = Field(ge=2, le=2)
    state: str = Field(pattern=r"^[A-Z]{2}$")
    embedding_model: str
    built_on: date
    chunk_count: int = Field(ge=1, le=MAX_CHUNKS)
    source_counts: dict[str, int]
    source_hashes: dict[str, str]
    failed_sources: dict[str, str]
    chunks_sha256: str
    vectors_sha256: str
    manifest_sha256: str


def digest(path: Path) -> str:
    """Stream a bounded artifact hash."""
    if path.stat().st_size > MAX_ARTIFACT_BYTES:
        raise ValueError("Index artifact exceeds size budget")
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_index(
    path: Path, *, expected_model: str = BGE.model_id
) -> tuple[Catalog, list[Chunk], np.ndarray]:
    """Read only complete, matching, non-synthetic corpus generations."""
    marker = path / "catalog.json"
    if marker.stat().st_size > 1_000_000:
        raise ValueError("Index catalog too large")
    catalog = Catalog.model_validate_json(marker.read_text(encoding="utf-8"))
    metadata, vector_file = path / "chunks.json", path / "vectors.npy"
    if catalog.embedding_model != expected_model:
        raise ValueError("Embedding model mismatch; rebuild index")
    if digest(metadata) != catalog.chunks_sha256 or digest(vector_file) != catalog.vectors_sha256:
        raise ValueError("Incomplete or modified index; rebuild")
    chunks = [Chunk.model_validate(c) for c in json.loads(metadata.read_text(encoding="utf-8"))]
    if (
        catalog.chunk_count != len(chunks)
        or dict(Counter(c.source_id for c in chunks)) != catalog.source_counts
        or set(catalog.source_counts) != set(catalog.source_hashes)
        or len({c.chunk_id for c in chunks}) != len(chunks)
        or any(
            c.state != catalog.state
            or c.synthetic
            or not c.source_id
            or c.authority_level == "live_unverified"
            or c.review_status != "pending"
            or c.audience not in {"tenant", "general"}
            or c.stage == "unknown"
            for c in chunks
        )
    ):
        raise ValueError("Invalid corpus provenance")
    vectors = np.load(vector_file, allow_pickle=False)
    if (
        vectors.ndim != 2
        or vectors.shape[0] != len(chunks)
        or vectors.shape[1] < 1
        or vectors.dtype != np.float32
        or not np.isfinite(vectors).all()
    ):
        raise ValueError("Invalid corpus vectors")
    return catalog, chunks, vectors


def validate_freshness(catalog: Catalog, chunks: list[Chunk], *, as_of: date | None = None) -> None:
    """Reject stale or future-dated public evidence instead of silently using it."""
    today = as_of or date.today()
    if not 0 <= (today - catalog.built_on).days <= MAX_CORPUS_AGE_DAYS:
        raise ValueError("Corpus build date outside supported freshness window")
    if any(
        not 0 <= (today - c.retrieved_date).days <= MAX_CORPUS_AGE_DAYS
        or c.retrieved_date > catalog.built_on
        for c in chunks
    ):
        raise ValueError("Source retrieval date outside supported freshness window")


def verify_manifest(catalog: Catalog, chunks: list[Chunk], manifest_path: Path) -> None:
    """Confirm disk chunks still match the explicit enabled source policy."""
    if digest(manifest_path) != catalog.manifest_sha256:
        raise ValueError("Source manifest changed; rebuild")
    manifest = load_manifest(manifest_path)
    enabled = {source.source_id: source for source in manifest.sources if source.enabled}
    if manifest.state != catalog.state:
        raise ValueError("Manifest state mismatch")
    if set(catalog.source_counts) | set(catalog.failed_sources) != set(enabled):
        raise ValueError("Index source coverage mismatch")
    for c in chunks:
        source = enabled.get(c.source_id)
        if source is None or (
            c.source_url != source.url
            or c.authority_level != source.authority_level
            or c.title != source.title
            or c.audience != source.audience
            or c.stage != section_stage(source, c.section)
            or c.city != source.city
            or c.county != source.county
            or c.city_aliases != source.city_aliases
            or c.county_allowlist != source.county_allowlist
            or c.excluded_cities != source.excluded_cities
            or c.effective_date != source.effective_date
            or set(c.topic_tags) != set(section_topics(source, c.section))
        ):
            raise ValueError("Chunk metadata does not match manifest")


def load_local_retriever(index_root: Path) -> tuple[Retriever | None, list[str]]:
    """Skip broken/missing indexes with a visible warning; load CPU model once."""
    messages: list[str] = []
    chunks: list[Chunk] = []
    vectors: list[np.ndarray] = []
    if not index_root.is_dir():
        return None, ["No local knowledge index; run the corpus build command."]
    # Include missing configured states in warnings; do not infer support from disk files.
    paths = sorted((index_root.parent / "sources").glob("*/manifest.yaml"))
    for manifest in paths:
        code = manifest.parent.name
        if len(code) != 2 or not code.isascii() or not code.isalpha():
            continue
        path = index_root / code
        try:
            catalog, loaded, matrix = load_index(path)
            if path.name.upper() != catalog.state:
                raise ValueError("Directory/state mismatch")
            if vectors and matrix.shape[1] != vectors[0].shape[1]:
                raise ValueError("Embedding dimension mismatch")
            # Detect a manifest changed since the build.
            verify_manifest(catalog, loaded, manifest)
            validate_freshness(catalog, loaded)
            chunks.extend(loaded)
            vectors.append(matrix)
            if catalog.failed_sources:
                messages.append(f"{catalog.state}: partial corpus; rebuild failed sources.")
        except (OSError, ValueError, TypeError):
            messages.append(f"{path.name.upper()}: index unavailable or stale; rebuild.")
    if not chunks:
        return None, messages or ["No local knowledge index; run the corpus build command."]
    try:
        return Retriever(chunks, np.concatenate(vectors), BGE(local_files_only=True)), messages
    except (OSError, ValueError, ImportError, RuntimeError):
        messages.append("Local embedding model unavailable; repair or rebuild the corpus.")
        return None, messages

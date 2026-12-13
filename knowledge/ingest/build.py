"""Build bounded public corpus artifacts from explicit state source manifests."""

import argparse
import hashlib
import json
import os
import re
import tempfile
from datetime import date
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

import numpy as np

from knowledge.embeddings import BGE
from knowledge.index_store import MAX_CHUNKS, Catalog, digest
from knowledge.ingest.chunk import chunk_sections
from knowledge.ingest.fetch import Fetcher
from knowledge.ingest.parse import parse
from knowledge.schema import Chunk, load_manifest


def build(
    manifest_path: Path,
    output: Path,
    *,
    allow_partial: bool = False,
    model: Any = None,
    fetcher: Any = None,
) -> Catalog:
    """Build from public sources; failed builds do not replace a working corpus."""
    manifest_digest = digest(manifest_path)
    manifest = load_manifest(manifest_path)
    if model is None:
        model = BGE()
    if fetcher is None:
        fetcher = Fetcher(set(manifest.allowed_domains))
    chunks: list[Chunk] = []
    counts: dict[str, int] = {}
    hashes: dict[str, str] = {}
    failures: dict[str, str] = {}
    for source in manifest.sources:
        if not source.enabled:
            continue
        assert source.source_id is not None
        try:
            data = fetcher.fetch(str(source.url))
            sections = parse(data, hierarchical=True)
            # A moved/missing heading is review-worthy, never silently widen a source.
            for rule in source.sections:
                if not any(
                    re.search(rule.heading_pattern, heading)
                    and (
                        not rule.required_text_pattern
                        or re.search(rule.required_text_pattern, text)
                    )
                    for heading, text in sections
                ):
                    raise LookupError("Configured source heading/page not found")
            batch = chunk_sections(sections, source, manifest.state, model.tokenizer, date.today())
            if not batch or len(chunks) + len(batch) > MAX_CHUNKS:
                raise ValueError("No matching text or corpus chunk limit exceeded")
            chunks.extend(batch)
            counts[source.source_id] = len(batch)
            hashes[source.source_id] = hashlib.sha256(data).hexdigest()
            print(f"{source.source_id}: {len(batch)} chunks (legal review pending)")
        except Exception as exc:
            # Public source ID and exception class only, never arbitrary response bodies.
            reason = (
                f"HTTP {exc.code}"
                if isinstance(exc, HTTPError)
                else "section selector missing"
                if isinstance(exc, LookupError)
                else type(exc).__name__
            )
            failures[source.source_id] = reason
            print(f"{source.source_id}: skipped ({reason})")
    if not chunks or (failures and not allow_partial):
        raise ValueError("Corpus build incomplete; inspect source warnings or use --allow-partial")
    # Incremental batches keep peak memory small.
    matrices = [
        np.asarray(model.encode([c.text for c in chunks[i : i + 32]]), dtype=np.float32)
        for i in range(0, len(chunks), 32)
    ]
    vectors = np.concatenate(matrices)
    if (
        vectors.ndim != 2
        or len(vectors) != len(chunks)
        or vectors.shape[1] < 1
        or not np.isfinite(vectors).all()
    ):
        raise ValueError("Invalid generated embeddings")
    if digest(manifest_path) != manifest_digest:
        raise ValueError("Source manifest changed during build")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".corpus-", dir=output.parent) as tmp:
        stage = Path(tmp)
        np.save(stage / "vectors.npy", vectors, allow_pickle=False)
        (stage / "chunks.json").write_text(
            json.dumps([c.model_dump(mode="json") for c in chunks], ensure_ascii=False),
            encoding="utf-8",
        )
        catalog = Catalog(
            format_version=2,
            state=manifest.state,
            embedding_model=model.model_id,
            built_on=date.today(),
            chunk_count=len(chunks),
            source_counts=counts,
            source_hashes=hashes,
            failed_sources=failures,
            chunks_sha256=digest(stage / "chunks.json"),
            vectors_sha256=digest(stage / "vectors.npy"),
            manifest_sha256=manifest_digest,
        )
        (stage / "catalog.json").write_text(catalog.model_dump_json(indent=2), encoding="utf-8")
        output.mkdir(parents=True, exist_ok=True)
        # Catalog is the commit marker; interruption before this makes loader fail closed.
        for name in ("chunks.json", "vectors.npy", "catalog.json"):
            os.replace(stage / name, output / name)
    print(f"{manifest.state}: {len(chunks)} chunks; {len(failures)} failed sources; review pending")
    return catalog


def main() -> int:
    """Build a single state using the original phase-6 CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    try:
        build(args.manifest, args.output, allow_partial=args.allow_partial)
    except (OSError, ValueError, ImportError, RuntimeError):
        print("Build failed. Check manifest, network/robots, and local embedding model.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

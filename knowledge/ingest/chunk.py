"""Section-aware token windows retaining source wording and metadata."""

import re
from datetime import date
from hashlib import sha256
from typing import Any

from knowledge.schema import Chunk, Source, Stage


def section_topics(source: Source, heading: str) -> list[str]:
    """Match configured heading selectors; do not tag unrelated sections."""
    if not source.sections:
        return source.topic_tags
    return sorted(
        {
            topic
            for rule in source.sections
            if re.search(rule.heading_pattern, heading)
            for topic in rule.topic_tags
        }
    )


def section_stage(source: Source, heading: str) -> Stage:
    """A mixed-stage source may explicitly label an individual section."""
    stages = {r.stage for r in source.sections if r.stage and re.search(r.heading_pattern, heading)}
    if len(stages) > 1:
        raise ValueError("Conflicting section stage metadata")
    return next(iter(stages), source.stage)


def chunk_sections(
    sections: list[tuple[str, str]],
    source: Source,
    state: str,
    tokenizer: Any,
    retrieved: date,
    size: int = 400,
    overlap: int = 60,
) -> list[Chunk]:
    """Retain original casing and punctuation when a fast tokenizer is available."""
    if not 300 <= size <= 500 or not 0 <= overlap < size:
        raise ValueError("Invalid chunk window")
    chunks: list[Chunk] = []
    for section_no, (section, text) in enumerate(sections):
        topics = section_topics(source, section)
        if not topics or "TODO_VERIFY" in section or "TODO_VERIFY" in text:
            continue
        offsets = None
        if getattr(tokenizer, "is_fast", False):
            encoded = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
            ids = encoded["input_ids"]
            offsets = encoded["offset_mapping"]
        else:
            ids = tokenizer.encode(text, add_special_tokens=False)
        for start in range(0, len(ids), size - overlap):
            end = min(start + size, len(ids))
            if offsets is not None:
                content = text[offsets[start][0] : offsets[end - 1][1]].strip()
            else:
                content = tokenizer.decode(ids[start:end], skip_special_tokens=True).strip()
            if content:
                key = sha256(
                    f"{state}|{source.url}|{section_no}|{start}|{content}".encode()
                ).hexdigest()
                chunks.append(
                    Chunk(
                        chunk_id=key,
                        text=content,
                        state=state,
                        source_url=source.url,
                        section=section,
                        authority_level=source.authority_level,
                        topic_tags=topics,
                        retrieved_date=retrieved,
                        effective_date=source.effective_date,
                        source_id=source.source_id,
                        title=source.title,
                        audience=source.audience,
                        stage=section_stage(source, section),
                        county=source.county,
                        city=source.city,
                        city_aliases=source.city_aliases,
                        county_allowlist=source.county_allowlist,
                        excluded_cities=source.excluded_cities,
                    )
                )
            if end == len(ids):
                break
    return chunks

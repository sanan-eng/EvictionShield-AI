"""Validated public source manifests and corpus provenance."""

import re
from datetime import date
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

Authority = Literal["statute", "court", "legal_aid", "government"]
Audience = Literal["tenant", "general", "landlord", "unknown"]
Stage = Literal["pre_court", "court", "general", "unknown"]


class SectionRule(BaseModel):
    """Only index matching headings (PDF headings are physical Page N)."""

    model_config = ConfigDict(extra="forbid")
    heading_pattern: str = Field(min_length=1, max_length=500)
    required_text_pattern: str | None = Field(default=None, max_length=500)
    stage: Stage | None = None
    topic_tags: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def valid_pattern(self) -> "SectionRule":
        try:
            re.compile(self.heading_pattern)
            if self.required_text_pattern:
                re.compile(self.required_text_pattern)
        except re.error as exc:
            raise ValueError("Invalid section heading pattern") from exc
        return self


class Source(BaseModel):
    """Curated candidate source; official origin is not legal review."""

    model_config = ConfigDict(extra="forbid")
    url: HttpUrl
    authority_level: Authority
    topic_tags: list[str]
    effective_date: date | None = None
    source_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")
    title: str | None = None
    audience: Audience = "unknown"
    stage: Stage = "unknown"
    county: str | None = None
    city: str | None = None
    city_aliases: list[str] = Field(default_factory=list)
    county_allowlist: list[str] = Field(default_factory=list)
    excluded_cities: list[str] = Field(default_factory=list)
    enabled: bool = True
    review_note: str = ""
    sections: list[SectionRule] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_sections(self) -> "Source":
        if any(not set(r.topic_tags).issubset(self.topic_tags) for r in self.sections):
            raise ValueError("Section topics must be declared in source topics")
        if not self.enabled and not self.review_note.strip():
            raise ValueError("Disabled sources require a review note")
        return self


class Manifest(BaseModel):
    """State-specific source policy and candidate catalog."""

    model_config = ConfigDict(extra="forbid")
    state: str = Field(pattern=r"^[A-Z]{2}$")
    allowed_domains: list[str] = Field(default_factory=list)
    sources: list[Source]

    @model_validator(mode="after")
    def validate_catalog(self) -> "Manifest":
        ids = [s.source_id for s in self.sources if s.source_id is not None]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate source ID")
        if len({str(s.url) for s in self.sources}) != len(self.sources):
            raise ValueError("Duplicate source URL")
        return self


class Chunk(BaseModel):
    """Searchable evidence; every corpus chunk remains pending legal review."""

    model_config = ConfigDict(extra="forbid")
    chunk_id: str
    text: str
    state: str
    source_url: HttpUrl
    section: str
    authority_level: Literal["statute", "court", "legal_aid", "government", "live_unverified"]
    topic_tags: list[str]
    retrieved_date: date
    effective_date: date | None = None
    synthetic: bool = False
    source_id: str | None = None
    title: str | None = None
    audience: Audience = "unknown"
    stage: Stage = "unknown"
    county: str | None = None
    city: str | None = None
    city_aliases: list[str] = Field(default_factory=list)
    county_allowlist: list[str] = Field(default_factory=list)
    excluded_cities: list[str] = Field(default_factory=list)
    review_status: Literal["pending"] = "pending"

    @model_validator(mode="after")
    def reject_pending(self) -> "Chunk":
        # A placeholder must never become displayed source content.
        if "TODO_VERIFY" in self.model_dump_json():
            raise ValueError("Pending source metadata or content")
        return self


def load_manifest(path: Path) -> Manifest:
    """Validate a manifest before any network or model work."""
    import yaml

    manifest = Manifest.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    if not manifest.allowed_domains:
        raise ValueError("Explicit allowed_domains required")
    for source in manifest.sources:
        p = urlsplit(str(source.url))
        if (
            p.scheme != "https"
            or p.hostname not in manifest.allowed_domains
            or p.username
            or p.password
            or p.port not in (None, 443)
            or p.fragment
        ):
            raise ValueError("Source URL outside HTTPS manifest allowlist")
        if not source.source_id or not source.title or not source.topic_tags:
            raise ValueError("Source ID, title and topic tags required")
        if source.enabled and (
            source.audience not in {"tenant", "general"}
            or source.stage not in {"pre_court", "general", "court"}
            or not source.sections
        ):
            raise ValueError("Enabled sources require audience, stage and section rules")
        if source.enabled and "TODO_VERIFY" in source.model_dump_json():
            raise ValueError("Enabled source contains TODO_VERIFY")
    if not any(s.enabled for s in manifest.sources):
        raise ValueError("No enabled sources")
    return manifest

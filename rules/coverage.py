"""Statewide information inventory; a county entry never certifies local law."""

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field, model_validator

from core.state import Model, NoticeType
from rules.source_research import Source

ROOT = Path(__file__).resolve().parent / "coverage"


def county_name(value: str) -> str:
    """Normalize a user-confirmed county label, not infer a location."""
    return " ".join(value.casefold().strip().removesuffix(" county").split())


class Topic(Model):
    """One recognized workflow category and its sourced general coverage."""

    notice_type: NoticeType
    capability: Literal["conditional_count", "information_only", "court_escalation", "clarify"]
    summary: str = Field(min_length=1)
    sources: list[Source] = Field(min_length=1)
    unresolved: str = Field(min_length=1)


class Coverage(Model):
    """Statewide geographic registry and explicit notice-type inventory."""

    state: str = Field(pattern=r"^[A-Z]{2}$")
    county_source: Source
    counties: list[str] = Field(min_length=1)
    topics: list[Topic] = Field(min_length=1)

    @model_validator(mode="after")
    def unique(self) -> "Coverage":
        normalized = [county_name(c) for c in self.counties]
        if "" in normalized or len(set(normalized)) != len(normalized):
            raise ValueError("Duplicate or empty county")
        if len({t.notice_type for t in self.topics}) != len(self.topics):
            raise ValueError("Duplicate notice category")
        return self

    def topic(self, notice: str) -> Topic | None:
        """Find the exact category, not a similar notice."""
        return next((t for t in self.topics if t.notice_type == notice), None)

    def contains_county(self, county: str) -> bool:
        """Check the county name against the statewide registry."""
        return county_name(county) in {county_name(c) for c in self.counties}

    def current(self, today: date) -> bool:
        """Expire research data rather than treat it as continually current."""
        return all(
            0 <= (today - s.retrieved).days <= 90
            for s in [self.county_source, *(s for t in self.topics for s in t.sources)]
        )


def load_coverage(state: str, *, root: Path = ROOT) -> Coverage | None:
    """Load strictly typed local public data without contacting a provider."""
    if len(state) != 2 or not state.isascii() or not state.isalpha():
        return None
    try:
        data = Coverage.model_validate(
            yaml.safe_load((root / f"{state.lower()}.yaml").read_text(encoding="utf-8"))
        )
        return data if data.state == state.upper() else None
    except (OSError, ValueError, yaml.YAMLError):
        return None

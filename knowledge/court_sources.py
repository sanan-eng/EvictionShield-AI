"""Allowlisted navigation and extraction targets for court-stage research."""

import re
from pathlib import Path

import yaml

from knowledge.schema import Source, load_manifest
from knowledge.web.passages import COURT_TOPIC

ROOT = Path(__file__).resolve().parents[1]


def court_sources(
    state: str,
    *,
    county: str | None = None,
    city: str | None = None,
    root: Path = ROOT,
) -> list[Source]:
    """Return only enabled court-tagged sources matching the confirmed public location."""
    if not re.fullmatch(r"[A-Z]{2}", state):
        return []
    try:
        manifest = load_manifest(root / "knowledge/sources" / state.lower() / "manifest.yaml")
    except (OSError, ValueError, yaml.YAMLError):
        return []
    if manifest.state != state:
        return []

    def normalize(value: str | None) -> str:
        return " ".join((value or "").casefold().split())

    return [
        source
        for source in manifest.sources
        if source.enabled
        and source.audience in {"tenant", "general"}
        and COURT_TOPIC in source.topic_tags
        and any(
            COURT_TOPIC in section.topic_tags and (section.stage or source.stage) == "court"
            for section in source.sections
        )
        and (
            not source.county
            or normalize(county).removesuffix(" county")
            == normalize(source.county).removesuffix(" county")
        )
        and (
            not source.county_allowlist
            or normalize(county).removesuffix(" county")
            in {normalize(value).removesuffix(" county") for value in source.county_allowlist}
        )
        and (
            not source.excluded_cities
            or normalize(city)
            and normalize(city) not in {normalize(value) for value in source.excluded_cities}
        )
        and (
            not source.city
            or normalize(city)
            in {normalize(source.city), *(normalize(alias) for alias in source.city_aliases)}
        )
    ]

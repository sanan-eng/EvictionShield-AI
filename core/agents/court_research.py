"""Court-stage public source research; never calculate dates or draft pleadings."""

import re
from pathlib import Path

import yaml

from core.agents.research import Search, _citation
from core.safety.citations import validate_claims
from core.safety.schemas import Claim
from core.state import CaseState, RightsSummary
from knowledge.retrieve import CourtSearch, court_case_matches
from knowledge.schema import Chunk
from knowledge.web.passages import COURT_TOPIC, passages, relevance

ROOT = Path(__file__).resolve().parents[2]
# This is a conservative selection filter, not a determination of legal meaning.
_TIMING_OR_INSTRUCTIONS = re.compile(
    r"\d|\b(?:days?|weeks?|months?|years?|hours?|deadline|within|until|"
    r"no later than|time period|due date|date by|file|filing|fill out|check box|"
    r"must|should|ask|pay|payment|move out|counterclaim|defenses?|you can|you may|you need to|"
    r"you have to|respond by|answer by|monday|tuesday|wednesday|thursday|friday|saturday|"
    r"sunday|january|february|march|april|june|july|august|september|october|november|december)\b",
    re.I,
)
COURT_STEPS = (
    "Contact qualified legal aid immediately.",
    "Keep copies of every court paper, envelope and delivery record.",
    "Record when and how each court paper arrived, separately from the earlier landlord notice.",
    "Locate the court name, case number and any printed hearing or response information.",
    "Gather your lease, rent records, receipts, notices and relevant correspondence.",
    "Ask legal help or the court about the court response requirements and hearing information.",
)


def court_reported(case: CaseState) -> bool:
    """Recognize court papers independently of the original landlord notice category."""
    return bool(
        (case.facts and case.facts.notice_type == COURT_TOPIC)
        or case.deadline_inputs.review_answers.get("court_papers_received") == "yes"
        or "summons" in case.flags
    )


def court_research_allowed(case: CaseState) -> bool:
    """Do not query a guessed, rejected or unsupported jurisdiction."""
    location = case.jurisdiction
    return bool(
        court_reported(case)
        and case.facts_confirmed
        and case.facts
        and location
        and location.confidence >= 0.8
        and "CONFIRM_LOCATION" not in location.local_rules_flags
        and (ROOT / "rules" / location.state.lower()).is_dir()
        and (ROOT / "knowledge/sources" / location.state.lower() / "manifest.yaml").is_file()
    )


def _safe_sentences(chunk: Chunk) -> list[str]:
    """Select only complete, general process statements with no timing or directions."""
    output: list[str] = []
    for _, paragraph in passages(chunk.text, chunk.section):
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            if (
                sentence
                and sentence[0].isupper()
                and sentence.rstrip("\"'”’").endswith(".")
                and 25 <= len(sentence) <= 340
                and not _TIMING_OR_INSTRUCTIONS.search(sentence)
                and relevance(sentence, COURT_TOPIC) >= 3
                and validate_claims(
                    [Claim(sentence=sentence, chunk_ids=[chunk.chunk_id])], [chunk.chunk_id]
                ).accepted
            ):
                output.append(sentence)
    return output


def court_research(case: CaseState, retriever: Search | None = None) -> dict[str, RightsSummary]:
    """Retrieve only court-stage evidence; deterministic selection, no LLM or PII query."""
    empty = RightsSummary(
        summary="No matching court-process evidence retrieved. Use the legal help contacts "
        "and official court links; no court deadline or filing instructions were determined."
    )
    if not court_research_allowed(case) or retriever is None:
        return {"rights": empty}
    assert case.jurisdiction is not None
    loc = case.jurisdiction
    try:
        chunks = (
            retriever.search_for_court(loc.state, county=loc.county, city=loc.city)
            if isinstance(retriever, CourtSearch)
            else []
        )
    except (OSError, ValueError, TypeError, ImportError, RuntimeError, yaml.YAMLError):
        return {"rights": empty}
    matching = [
        c for c in chunks if court_case_matches(c, loc.state, county=loc.county, city=loc.city)
    ]
    local = [c for c in matching if c.authority_level != "live_unverified"]
    sources = local or matching
    if not sources:
        return {"rights": empty}
    lines = [
        (
            "CURATED OFFICIAL SOURCES — LEGAL REVIEW PENDING."
            if local
            else "UNVERIFIED LIVE RESEARCH — verify the source directly."
        ),
        "General court-process excerpts, not a conclusion about your case or a court deadline.",
    ]
    citations = {}
    seen_urls: set[str] = set()
    seen_sentences: set[str] = set()
    for chunk in sources:
        url = str(chunk.source_url)
        if url in seen_urls:
            continue
        selected = next((s for s in _safe_sentences(chunk) if s not in seen_sentences), None)
        if selected is None:
            continue
        seen_urls.add(url)
        seen_sentences.add(selected)
        citations[chunk.chunk_id] = _citation(chunk)
        lines.append(f"\n[{len(citations)}] {selected}")
        if len(citations) == 3:
            break
    if not citations:
        # Link retrieved sources without claiming the content applies to the case.
        lines.append("\nNo suitable general process excerpt; review the retrieved source links.")
        for c in sources:
            url = str(c.source_url)
            if url not in seen_urls:
                citations[c.chunk_id] = _citation(c)
                seen_urls.add(url)
            if len(citations) == 3:
                break
    lines.append("\nSources (not legally reviewed):")
    for number, citation in enumerate(citations.values(), 1):
        lines.append(
            f"[{number}] {citation.source_url}\n"
            f"    {citation.section}; retrieved {citation.effective_or_retrieved_date}"
        )
    lines.append(
        "\nConfirm the type of court paper, filing requirements and hearing information "
        "with qualified legal assistance. Earlier notice dates are not court deadlines."
    )
    return {"rights": RightsSummary(summary="\n".join(lines), citations=list(citations.values()))}

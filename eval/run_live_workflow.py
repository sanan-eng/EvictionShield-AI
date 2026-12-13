"""Optional two-case real Ollama + local corpus workflow on fictional PDFs only."""

import argparse
import io
import json
import os
import re
from dataclasses import dataclass, field
from time import perf_counter
from unittest.mock import patch

from dotenv import load_dotenv

from app.export import export_draft
from core.agents.document import analyze_with_diagnostics
from core.agents.jurisdiction import resolve_address
from core.documents.extractor import extract
from core.llm.config import configured
from core.llm.gateway import Gateway
from core.state import CaseState, Jurisdiction, NoticeFacts, RawInput
from eval.e2e_cases import ROOT
from eval.run_e2e import OFFLINE_ENV, _write_report
from knowledge.index_store import load_local_retriever
from knowledge.retrieve import CaseSearch, case_matches
from knowledge.schema import Chunk


class RecordingSearch:
    """Track local chunk IDs in memory to check response citation provenance."""

    def __init__(self, delegate: CaseSearch) -> None:
        self.delegate = delegate
        self.chunks: list[Chunk] = []

    def search_for_case(
        self,
        query: str,
        state: str,
        topics: set[str] | None = None,
        *,
        county: str | None = None,
        city: str | None = None,
    ) -> list[Chunk]:
        result = self.delegate.search_for_case(
            query,
            state,
            topics,
            county=county,
            city=city,
        )
        self.chunks.extend(result)
        return result

    def search(self, query: str, state: str, topics: set[str] | None = None) -> list[Chunk]:
        return self.search_for_case(query, state, topics)


def citations_match(case: CaseState, chunks: list[Chunk]) -> bool:
    """Check URLs, source metadata, jurisdiction and pending labels, not legal truth."""
    if not case.rights or not case.rights.citations or not case.facts or not case.jurisdiction:
        return False
    by_id = {c.chunk_id: c for c in chunks}
    for cite in case.rights.citations:
        source = by_id.get(cite.chunk_id)
        if (
            source is None
            or not case_matches(
                source,
                case.jurisdiction.state,
                {case.facts.notice_type},
                county=case.jurisdiction.county,
                city=case.jurisdiction.city,
            )
            or source.authority_level == "live_unverified"
            or cite.authority_level != source.authority_level
            or cite.source_url != str(source.source_url)
            or cite.effective_or_retrieved_date != (source.effective_date or source.retrieved_date)
            or "Legal review pending" not in (cite.section or "")
        ):
            return False
    return "LEGAL REVIEW PENDING" in case.rights.summary


@dataclass
class LiveResult:
    """Aggregate outcome without retaining notice contents."""

    state: str
    extraction_exact: int = 0
    extraction_total: int = 0
    grounded_exact: int = 0
    location_match: bool = False
    grounded_location_match: bool = False
    corrections: int = 0
    checks: dict[str, bool] = field(default_factory=dict)
    seconds: float = 0.0
    error: str | None = None

    @property
    def passed(self) -> bool:
        return bool(self.checks and all(self.checks.values()) and not self.error)


def _case(
    state: str,
    stem: str,
    gateway: Gateway,
    local: CaseSearch,
    research_gateway: Gateway,
    *,
    hosted_research: bool = False,
) -> LiveResult:
    """Simulate only synthetic human corrections; never silently confirm real facts."""
    result = LiveResult(state)
    start = perf_counter()
    try:
        from docx import Document
        from langgraph.types import Command

        from core.graph import build_graph

        record = json.loads((ROOT / "notices" / f"{stem}.json").read_text(encoding="utf-8"))
        expected = NoticeFacts.model_validate(record["facts"])
        # Paths are fixed by this evaluator; ignore any filename from document data.
        outcome = analyze_with_diagnostics(
            extract(ROOT / "notices" / f"{stem}.pdf"),
            gateway,
            synthetic=True,
        )
        extracted = outcome.facts
        known_location = resolve_address(expected.property_address or "")
        if known_location.state != state:
            raise ValueError("Unexpected fixture state")
        try:
            actual_location = resolve_address(extracted.property_address or "")
        except ValueError:
            actual_location = Jurisdiction(
                state="ZZ", confidence=0, local_rules_flags=["CONFIRM_LOCATION"]
            )
        fields = [name for name in NoticeFacts.model_fields if name != "confidence"]
        result.extraction_total = len(fields)
        result.extraction_exact = sum(
            getattr(outcome.raw, name) == getattr(expected, name) for name in fields
        )
        result.grounded_exact = sum(
            getattr(extracted, name) == getattr(expected, name) for name in fields
        )
        result.corrections = result.extraction_total - result.grounded_exact
        expected_location = (known_location.state, known_location.county, known_location.city)
        try:
            raw_location = resolve_address(outcome.raw.property_address or "")
            result.location_match = (
                raw_location.state,
                raw_location.county,
                raw_location.city,
            ) == expected_location
        except ValueError:
            pass
        result.grounded_location_match = (
            actual_location.state,
            actual_location.county,
            actual_location.city,
        ) == expected_location
        retriever = RecordingSearch(local)
        graph = build_graph(demo=False, retriever=retriever, gateway=research_gateway)
        config = {"configurable": {"thread_id": f"live-fixture-{state}"}}
        graph.invoke(
            CaseState(
                raw_input=RawInput(), facts=extracted, jurisdiction=actual_location
            ).model_dump(),
            config,
        )
        paused = graph.get_state(config)
        result.checks["fact_confirmation_gate"] = (
            paused.next == ("confirm",)
            and paused.values.get("deadline") is None
            and not retriever.chunks
        )
        # The synthetic evaluator acts as the human reviewing facts, comparing
        # the real model result against ground truth before resuming the graph.
        corrected = expected.model_copy(update={"confidence": {name: 1.0 for name in fields}})
        reviewed_location = known_location.model_copy(
            update={
                "confidence": 1.0,
                "local_rules_flags": [
                    flag for flag in known_location.local_rules_flags if flag != "CONFIRM_LOCATION"
                ],
            }
        )
        case = CaseState.model_validate(
            graph.invoke(
                Command(
                    resume={
                        "confirmed": True,
                        "facts": corrected.model_dump(mode="json"),
                        "jurisdiction": reviewed_location.model_dump(),
                        "deadline_inputs": {},
                    }
                ),
                config,
            )
        )
        result.checks["no_unreviewed_deadline"] = bool(
            case.deadline
            and case.deadline.response_deadline is None
            and case.deadline.reviewed_by is None
        )
        result.checks["local_source_citations"] = citations_match(case, retriever.chunks)
        result.checks["source_excerpt_selected"] = bool(
            case.rights and re.search(r"^\[\d+\] (?!https?://)\S", case.rights.summary, re.M)
        )
        if hosted_research:
            result.checks["groq_research_selected"] = bool(
                case.rights and "AI-selected source excerpts" in case.rights.summary
            )
        result.checks["aid_before_drafts"] = bool(case.aid)
        result.checks["approval_gate"] = (
            graph.get_state(config).next == ("approve",)
            and len(case.drafts) == 3
            and all(not d.approved and d.review_required for d in case.drafts)
        )
        if result.checks["approval_gate"]:
            final = CaseState.model_validate(graph.invoke(Command(resume=True), config))
            result.checks["approved_drafts"] = (
                len(final.drafts) == 3
                and all(d.approved for d in final.drafts)
                and not graph.get_state(config).next
                and final.deadline == case.deadline
            )
            doc = Document(io.BytesIO(export_draft(final.drafts[0], "docx")))
            exported = "\n".join(p.text for p in doc.paragraphs)
            result.checks["export_review_warning"] = (
                "REVIEW REQUIRED" in exported
                and "No response deadline established" in exported
                and export_draft(final.drafts[0], "pdf").startswith(b"%PDF")
            )
    except Exception as exc:
        result.error = type(exc).__name__
    finally:
        result.seconds = perf_counter() - start
    return result


def main() -> int:
    """Exercise local corpus and local extraction; optional Groq public research."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research-provider", choices=("ollama", "groq"), default="ollama")
    args = parser.parse_args()
    load_dotenv(ROOT.parent / ".env", override=False)
    with patch.dict(
        os.environ, {**OFFLINE_ENV, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    ):
        try:
            available = configured()
            provider = available.get("ollama")
            if provider is None or provider.hosted:
                raise ValueError("Local Ollama model required")
            retriever, _ = load_local_retriever(ROOT.parent / "knowledge" / "index")
            if retriever is None:
                raise ValueError("Local corpus unavailable")
            gateway = Gateway([provider])
            research_provider = available.get(args.research_provider)
            if research_provider is None:
                raise ValueError("Research provider not configured")
            # A single research provider makes the benchmark attribution clear.
            research_gateway = Gateway([research_provider], attempts=1)
        except Exception as exc:
            _write_report(
                "e2e-live-workflow.md",
                "# Live workflow not run\n\n"
                f"Prerequisite failure: {type(exc).__name__}. "
                "Configure Ollama and build CA/NY indexes first.\n",
            )
            return 1
        results = [
            _case(
                state,
                stem,
                gateway,
                retriever,
                research_gateway,
                hosted_research=args.research_provider == "groq",
            )
            for state, stem in (("CA", "notice_00"), ("NY", "notice_01"))
        ]
    lines = [
        "# Phase 11 — real local workflow",
        "",
        f"Two fictional PDFs; actual local Ollama extraction. Research: {args.research_provider}. "
        "No Tavily. Groq, if selected, receives public research content only.",
        "Synthetic reviewer corrects grounded facts against ground truth before confirmation.",
        "Workflow success after correction is not raw model accuracy or legal approval.",
        "",
        "| State | Workflow | Raw matches | Grounded matches | "
        "ZIP raw / grounded | Human corrections | Seconds |",
        "|---|---|---:|---:|---|---:|---:|",
    ]
    for r in results:
        status = "PASS" if r.passed else f"FAIL ({r.error or 'check failed'})"
        lines.append(
            f"| {r.state} | {status} | {r.extraction_exact}/{r.extraction_total} "
            f"| {r.grounded_exact}/{r.extraction_total} "
            f"| {'yes' if r.location_match else 'no'} / "
            f"{'yes' if r.grounded_location_match else 'no'} "
            f"| {r.corrections} | {r.seconds:.2f} |"
        )
    lines.extend(["", "## Workflow checks", ""])
    for r in results:
        lines.extend(
            f"- {r.state} {name}: {'PASS' if ok else 'FAIL'}" for name, ok in r.checks.items()
        )
    lines.extend(
        ["", "Source metadata and excerpt presence checked; legal applicability unmeasured.", ""]
    )
    name = "e2e-live-hybrid.md" if args.research_provider == "groq" else "e2e-live-workflow.md"
    _write_report(name, "\n".join(lines))
    return int(any(not r.passed for r in results))


if __name__ == "__main__":
    raise SystemExit(main())

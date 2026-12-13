"""Search a built public index with notice-stage filters and source provenance."""

import argparse
from pathlib import Path

from dotenv import load_dotenv

from core.agents.court_research import court_research
from core.agents.research import curated_evidence
from core.llm.exceptions import LLMError
from core.llm.gateway import from_env
from core.state import CaseState, Jurisdiction, NoticeFacts, RawInput
from knowledge.embeddings import BGE
from knowledge.index_store import load_index, validate_freshness, verify_manifest
from knowledge.retrieve import Retriever
from knowledge.web.passages import TOPICS

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Search a local index; no Tavily calls and no tenant document."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", help="Optional free public query (no private details)")
    parser.add_argument("--state", default="CA")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--topic", choices=list(TOPICS))
    scope.add_argument("--court", action="store_true", help="Court-only public retrieval")
    parser.add_argument("--county")
    parser.add_argument("--city")
    parser.add_argument("--index", type=Path)
    parser.add_argument("--research", action="store_true")
    args = parser.parse_args()
    state = args.state.upper()
    if len(state) != 2 or not state.isascii() or not state.isalpha():
        parser.error("State must be a two-letter code")
    if args.research and not (args.topic or args.court):
        parser.error("--research requires --topic or --court")
    try:
        path = args.index or ROOT / "knowledge/index" / state.lower()
        catalog, chunks, vectors = load_index(path)
        manifest = ROOT / "knowledge/sources" / state.lower() / "manifest.yaml"
        if catalog.state != state:
            raise ValueError("Index does not match state")
        verify_manifest(catalog, chunks, manifest)
        validate_freshness(catalog, chunks)
        print(f"Local corpus: {state}; {catalog.chunk_count} passages; built {catalog.built_on}")
        if catalog.failed_sources:
            print("WARNING: partial corpus; some sources failed.")
        retriever = Retriever(chunks, vectors, BGE(local_files_only=True))
        if args.court:
            results = retriever.search_for_court(state, county=args.county, city=args.city)
        elif args.topic:
            results = retriever.search_for_case(
                args.topic,
                state,
                county=args.county,
                city=args.city,
            )
        else:
            results = retriever.search(args.query or "notice information", state)
    except (OSError, ValueError, ImportError, RuntimeError):
        print("No usable local knowledge index. Run scripts.build_knowledge first.")
        return 1
    for c in results:
        print(f"{c.title} | {c.section} | {c.audience}/{c.stage}")
        print(f"{c.source_url} | retrieved {c.retrieved_date} | LEGAL REVIEW PENDING")
    print(f"{len(results)} local results (no Tavily search)")
    if args.research and args.court:
        case = CaseState(
            raw_input=RawInput(),
            facts=NoticeFacts(notice_type="petition_summons"),
            facts_confirmed=True,
            jurisdiction=Jurisdiction(
                state=state, city=args.city, county=args.county, confidence=1
            ),
        )
        print("\n" + court_research(case, retriever)["rights"].summary)
    elif args.research and results:
        load_dotenv(ROOT / ".env")
        try:
            gateway = from_env()
        except LLMError:
            gateway = None
        rights = curated_evidence(results, state, args.topic, gateway)
        print("\n" + rights.summary)
    return int(not results)


if __name__ == "__main__":
    raise SystemExit(main())

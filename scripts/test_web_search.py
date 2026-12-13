"""Explicit live smoke test using only a fixed public topic (no tenant data)."""

import argparse
import time

from dotenv import load_dotenv

from core.agents.research import live_evidence
from core.llm.exceptions import LLMError
from core.llm.gateway import from_env as gateway_from_env
from knowledge.web.tavily import from_env


def main() -> int:
    """Show search/extraction evidence and optionally test model selection."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", choices=["CA", "NY"], default="CA")
    parser.add_argument(
        "--topic", choices=["pay_or_quit", "rent_demand", "cure_or_quit", "no_fault_termination"]
    )
    parser.add_argument("--research", action="store_true")
    args = parser.parse_args()
    load_dotenv()
    topic = args.topic or ("pay_or_quit" if args.state == "CA" else "rent_demand")
    start = time.monotonic()
    chunks = from_env(None).search(topic, args.state, {topic})
    for chunk in chunks:
        print(f"{chunk.source_url} | {chunk.section} | {chunk.retrieved_date}")
    extracted = sum(c.section.startswith("Tavily Extract") for c in chunks)
    print(
        f"{len(chunks)} unverified passages; {extracted} extracted "
        f"({time.monotonic() - start:.2f}s)"
    )
    if args.research:
        try:
            gateway = gateway_from_env()
        except LLMError:
            gateway = None
        rights = live_evidence(chunks, args.state, topic, gateway)
        print("\n" + rights.summary)
        print(f"\nCitations: {len(rights.citations)}; rejected selections: {rights.removed_claims}")
    return int(not chunks)


if __name__ == "__main__":
    raise SystemExit(main())

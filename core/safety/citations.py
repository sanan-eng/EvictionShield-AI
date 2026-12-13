"""Reference validation, not semantic entailment or legal verification."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from core.safety.schemas import Claim


@dataclass(repr=False)
class CitationReport:
    """Local-only report; removed text may contain private data."""

    accepted: list[Claim] = field(default_factory=list)
    removed: list[tuple[str, str]] = field(default_factory=list)


def validate_claims(claims: Iterable[Claim], retrieved_ids: Iterable[str]) -> CitationReport:
    """Drop uncited, unknown-reference, or multi-sentence claim records."""
    allowed = set(retrieved_ids)
    report = CitationReport()
    for claim in claims:
        if not claim.sentence.strip() or re.search(r"[.!?]\s+\S|\n", claim.sentence.strip()):
            reason = "Expected one sentence"
        elif not claim.chunk_ids:
            reason = "Missing chunk reference"
        elif any(ref not in allowed for ref in claim.chunk_ids):
            reason = "Unknown chunk reference"
        else:
            report.accepted.append(claim)
            continue
        report.removed.append((claim.sentence, reason))
    return report

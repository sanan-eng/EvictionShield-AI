"""Compare configured providers on known bundled fictional notices only.

Raw model output and locally grounded values are scored separately using the
same inference call. Never accept arbitrary input or send genuine notices.
Reports contain counts and field identifiers, not extracted values or prompts.
"""

import argparse
import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from unittest.mock import patch

from dotenv import load_dotenv

from core.agents.document import analyze_with_diagnostics
from core.agents.jurisdiction import resolve_address
from core.documents.extractor import extract
from core.llm.base import Provider
from core.llm.config import configured
from core.llm.gateway import Gateway
from core.state import NoticeFacts
from eval.e2e_cases import ROOT
from eval.run_e2e import OFFLINE_ENV, TARGETS, ExtractionMetrics, _write_report

FIXTURE_HASHES = ROOT / "phase11_1_fixture_hashes.json"


def checked_fixture(stem: str) -> tuple[Path, NoticeFacts]:
    """Read only hash-verified artifacts from the original synthetic corpus."""
    if stem not in {f"notice_{n:02d}" for n in range(10)}:
        raise ValueError("Not a bundled fixture")
    hashes = json.loads(FIXTURE_HASHES.read_text(encoding="utf-8"))
    folder = ROOT / "notices"

    def require_hash(name: str) -> Path:
        if name not in hashes or Path(name).name != name:
            raise ValueError("Unlisted fixture")
        path = folder / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != hashes[name]:
            raise ValueError("Fixture changed; cloud transmission blocked")
        return path

    record_path = require_hash(stem + ".json")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    filename = record["file"]
    if filename not in {stem + ".pdf", stem + ".jpg"}:
        raise ValueError("Unexpected fixture filename")
    return require_hash(filename), NoticeFacts.model_validate(record["facts"])


@dataclass
class ProviderResult:
    """Aggregate metrics with field-only failure diagnostics."""

    provider: str
    model: str
    raw: ExtractionMetrics = field(default_factory=ExtractionMetrics)
    grounded: ExtractionMetrics = field(default_factory=ExtractionMetrics)
    rows: list[tuple[str, str, str, float]] = field(default_factory=list)
    zip_raw: int = 0
    zip_grounded: int = 0

    def record(
        self,
        stem: str,
        expected: NoticeFacts,
        raw: NoticeFacts | None,
        grounded: NoticeFacts | None,
        seconds: float,
    ) -> None:
        self.raw.record(expected, raw, seconds)
        self.grounded.record(expected, grounded, seconds)
        raw_missing = [k for k in TARGETS if raw is None or getattr(raw, k) != getattr(expected, k)]
        grounded_missing = [
            k for k in TARGETS if grounded is None or getattr(grounded, k) != getattr(expected, k)
        ]
        self.rows.append(
            (stem, ", ".join(raw_missing) or "none", ", ".join(grounded_missing) or "none", seconds)
        )
        try:
            want = resolve_address(expected.property_address or "")
            for current, field_name in ((raw, "zip_raw"), (grounded, "zip_grounded")):
                if current is None:
                    continue
                try:
                    loc = resolve_address(current.property_address or "")
                except ValueError:
                    continue
                if (loc.state, loc.county, loc.city) == (want.state, want.county, want.city):
                    setattr(self, field_name, getattr(self, field_name) + 1)
        except ValueError:
            pass


def benchmark(provider: Provider, limit: int, pause: float) -> ProviderResult:
    """Test one provider without fallback or response cache to give fair attribution."""
    result = ProviderResult(provider.name, provider.model)
    gateway = Gateway([provider], attempts=1)
    for i in range(limit):
        stem = f"notice_{i:02d}"
        # Verify hashes before inference; if anything changed, stop rather than
        # risk treating an arbitrary user file as a public synthetic notice.
        path, expected = checked_fixture(stem)
        start = time.perf_counter()
        try:
            outcome = analyze_with_diagnostics(extract(path), gateway, synthetic=True)
            raw, grounded = outcome.raw, outcome.facts
        except Exception as exc:
            raw = grounded = None
            print(f"{provider.name}/{stem}: {type(exc).__name__}")
        elapsed = time.perf_counter() - start
        result.record(stem, expected, raw, grounded, elapsed)
        print(f"{provider.name}/{stem}: {'completed' if raw else 'failed'} ({elapsed:.2f}s)")
        if provider.hosted and i + 1 < limit and pause:
            time.sleep(pause)
    return result


def report(results: list[ProviderResult], limit: int) -> str:
    """Present raw accuracy, post-validation accuracy and real measured timings."""
    lines = [
        "# Phase 11.1 — provider comparison",
        "",
        f"{limit}/10 original fictional notices per provider.",
        "One response per notice, no provider fallback or persistent cache.",
        "Grounded scores include deterministic corrections from the same notice text; "
        "they do not measure raw model quality.",
        "",
        "| Provider | Model | Raw exact match | Grounded exact match | "
        "Location raw / grounded | Failed calls | Mean seconds |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        total = sum(r.raw.total.values())
        raw = sum(r.raw.correct.values())
        grounded = sum(r.grounded.correct.values())
        n = len(r.rows)
        mean = sum(r.raw.times) / n if n else 0.0
        lines.append(
            f"| {r.provider} | {r.model} | {raw}/{total} ({raw / total:.1%}) "
            f"| {grounded}/{total} ({grounded / total:.1%}) "
            f"| {r.zip_raw}/{n} / {r.zip_grounded}/{n} | {r.raw.failures}/{n} | {mean:.2f} |"
        )
    for r in results:
        lines += [
            "",
            f"## {r.provider} / {r.model}",
            "",
            "| Field | Raw | Grounded | Target | Grounded status |",
            "|---|---:|---:|---:|---|",
        ]
        for name, target in TARGETS.items():
            n = r.raw.total[name]
            raw, after = r.raw.correct[name], r.grounded.correct[name]
            lines.append(
                f"| {name} | {raw}/{n} | {after}/{n} | {target:.0%} | "
                f"{'PASS' if after / n >= target else 'NOT MET'} |"
            )
        lines.extend(
            [
                "",
                "| Fixture | Raw mismatches (fields) | Grounded mismatches (fields) | Seconds |",
                "|---|---|---|---:|",
            ]
        )
        lines.extend(
            f"| {stem} | {raw} | {after} | {seconds:.2f} |" for stem, raw, after, seconds in r.rows
        )
    lines += [
        "",
        "Location matching checks state/county/city resolved from ZIP, not legal coverage.",
        "Targets are engineering targets, not legal accuracy. A pilot is not the full benchmark.",
        "Latencies include local PDF/OCR and response validation, "
        "but exclude inter-request pauses.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    """Explicit cloud benchmark; select provider(s) and fixture count."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("ollama", "groq", "both"), default="both")
    parser.add_argument("--limit", type=int, choices=range(1, 11), default=2)
    parser.add_argument(
        "--pause",
        type=float,
        default=15.0,
        help="Seconds between hosted requests; not included in latency.",
    )
    args = parser.parse_args()
    if not 0 <= args.pause <= 120:
        parser.error("Pause must be between 0 and 120 seconds")
    load_dotenv(ROOT.parent / ".env", override=False)
    names = ["ollama", "groq"] if args.provider == "both" else [args.provider]
    try:
        available = configured()
        providers = [available[name] for name in names]
        # Validate every intended input before any provider receives data.
        for i in range(args.limit):
            checked_fixture(f"notice_{i:02d}")
    except (OSError, ValueError, KeyError, RuntimeError):
        print(
            "Configure selected provider(s) and keep original bundled synthetic notices unchanged."
        )
        return 1
    with patch.dict(os.environ, OFFLINE_ENV):
        results = [benchmark(provider, args.limit, args.pause) for provider in providers]
    name = "phase11.1-provider-comparison.md" if args.limit == 10 else "phase11.1-provider-pilot.md"
    _write_report(name, report(results, args.limit))
    # Missing targets are reported rather than hidden; a failed provider or
    # below-target result makes the command nonzero.
    return int(any(not r.grounded.meets_targets for r in results))


if __name__ == "__main__":
    raise SystemExit(main())

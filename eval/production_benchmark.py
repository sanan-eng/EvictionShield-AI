"""Measure actual local and approved-masked extraction on immutable fictional fixtures."""

import argparse
import os
from time import perf_counter, sleep
from unittest.mock import patch

from dotenv import load_dotenv

from core.agents.document import analyze_with_diagnostics
from core.agents.fast_document import analyze_fast_notice
from core.documents.extractor import extract
from core.llm.config import configured
from core.llm.gateway import Gateway
from core.safety.fast_preview import prepare_fast_notice
from eval.compare_providers import checked_fixture
from eval.run_e2e import OFFLINE_ENV, ROOT, ExtractionMetrics, _write_report


def run(provider_name: str, pause: float = 15) -> ExtractionMetrics:
    """No fallback or cache; Groq sees only the same mask used by real fast mode."""
    provider = configured().get(provider_name)
    if provider is None:
        raise ValueError("Configured provider unavailable.")
    if (provider_name == "groq") != provider.hosted:
        raise ValueError("Provider privacy mismatch.")
    fixtures = [checked_fixture(f"notice_{i:02d}") for i in range(10)]
    result = ExtractionMetrics()
    gateway = Gateway([provider], attempts=1)
    for index, (path, expected) in enumerate(fixtures):
        start = perf_counter()
        actual = None
        try:
            text = extract(path)
            if provider.hosted:
                prepared = prepare_fast_notice(text, provider.model)
                actual = analyze_fast_notice(
                    prepared, gateway, approved_fingerprint=prepared.fingerprint
                ).facts
            else:
                actual = analyze_with_diagnostics(text, gateway, synthetic=False).facts
        except Exception as exc:
            print(f"{provider_name}/fixture-{index:02d}: {type(exc).__name__}")
        result.record(expected, actual, perf_counter() - start)
        print(
            f"{provider_name}/fixture-{index:02d}: "
            f"{'completed' if actual is not None else 'failed'}"
        )
        if provider.hosted and index < len(fixtures) - 1:
            sleep(pause)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["ollama", "groq", "both"], default="both")
    parser.add_argument("--pause", type=float, default=15)
    args = parser.parse_args()
    if not 0 <= args.pause <= 120:
        parser.error("Pause must be between 0 and 120 seconds.")
    load_dotenv(ROOT.parent / ".env", override=False)
    names = ["ollama", "groq"] if args.provider == "both" else [args.provider]
    failed = False
    with patch.dict(os.environ, OFFLINE_ENV):
        for name in names:
            try:
                metrics = run(name, args.pause)
            except (OSError, ValueError, RuntimeError):
                print(f"{name}: provider or original fixture unavailable.")
                failed = True
                continue
            total = sum(metrics.total.values())
            accuracy = sum(metrics.correct.values()) / total if total else 0.0
            accepted = metrics.meets_targets and accuracy >= 0.95
            _write_report(
                f"production-{name}-extraction.md",
                metrics.report()
                .replace(
                    "# Phase 11 — live local extraction", f"# Production pilot — {name} extraction"
                )
                .replace(
                    "Synthetic documents only. Actual local inference; no hosted fallback.",
                    "Synthetic documents only. Actual approved-masked Groq inference "
                    "or private Ollama inference; no provider fallback.",
                )
                + f"\nProduction pilot overall threshold: 95%; met: {accepted}.\n"
                "Masked hosted inference is used for Groq; local private inference for Ollama.\n"
                "Ten fictional notices are a pilot, not representative real-world validation.\n",
            )
            failed = failed or not accepted
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

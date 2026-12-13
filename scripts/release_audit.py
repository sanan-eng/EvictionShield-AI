"""Fail-closed release evidence audit; never grant legal or security certification."""

import argparse
import subprocess
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from core.agents.aid import load_directory, source_is_current
from knowledge.index_store import load_index, validate_freshness, verify_manifest
from knowledge.schema import load_manifest
from rules.approval import review_blockers
from rules.engine import load_rule
from scripts.security_check import scan, tracked_paths

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str


def inspect_artifacts(root: Path, *, today: date | None = None) -> list[Check]:
    """Check public artifacts and actual reviewed-rule metadata without network."""
    now = today or date.today()
    checks = []
    for state, notice in (("CA", "pay_or_quit"), ("NY", "rent_demand")):
        folder = state.lower()
        try:
            rule = load_rule(root / "rules" / folder / f"{notice}.yaml")
            blockers = review_blockers(rule, now, root=root / "rules")
            if rule.state != state or rule.notice_type != notice:
                blockers.append("Rule scope mismatch")
            checks.append(
                Check(
                    f"{state} legal rule review",
                    not blockers,
                    "; ".join(blockers)
                    or "Trusted external signature accepted; case review still required.",
                )
            )
        except Exception:
            checks.append(Check(f"{state} legal rule review", False, "Missing or invalid rule."))
        try:
            manifest_path = root / "knowledge/sources" / folder / "manifest.yaml"
            manifest = load_manifest(manifest_path)
            checks.append(
                Check(
                    f"{state} source manifest",
                    manifest.state == state,
                    f"{sum(s.enabled for s in manifest.sources)} enabled sources.",
                )
            )
            cat, chunks, _ = load_index(root / "knowledge/index" / folder)
            verify_manifest(cat, chunks, manifest_path)
            validate_freshness(cat, chunks, as_of=now)
            # Check statewide, non-synthetic coverage for each promised notice group.
            topics = {
                t
                for c in chunks
                if not c.city and not c.county and not c.county_allowlist
                for t in c.topic_tags
                if c.stage in ({"court"} if t == "petition_summons" else {"pre_court", "general"})
            }
            needed = {notice, "cure_or_quit", "no_fault_termination", "petition_summons"}
            missing = needed - topics
            checks.append(
                Check(
                    f"{state} local corpus",
                    not cat.failed_sources and not missing,
                    f"{cat.chunk_count} chunks; {len(cat.failed_sources)} failed sources; "
                    f"missing topic coverage: {', '.join(sorted(missing)) or 'none'}",
                )
            )
        except Exception as exc:
            checks.append(
                Check(
                    f"{state} local corpus",
                    False,
                    f"Unavailable, stale or invalid ({type(exc).__name__}); rebuild.",
                )
            )
    for state in ("CA", "NY", "US"):
        try:
            directory = load_directory(root / "data/legal_aid" / f"{state.lower()}.yaml")
            active = [e for e in directory.entries if source_is_current(e, now)]
            has_statewide = any(not e.counties and not e.cities for e in active)
            checks.append(
                Check(
                    f"{state} legal-aid directory",
                    directory.state == state and has_statewide,
                    f"{len(active)} current source-checked entries.",
                )
            )
        except Exception:
            checks.append(
                Check(f"{state} legal-aid directory", False, "Missing or invalid directory.")
            )
    hits = scan(root, tracked_paths(root))
    checks.append(
        Check(
            "Heuristic secrets/private-path scan",
            not hits,
            f"{len(hits)} potential issue(s); not a comprehensive audit.",
        )
    )
    return checks


def command(name: str, args: list[str], *, timeout: int = 600) -> Check:
    """Run a project gate and record status without echoing model outputs or secrets."""
    try:
        result = subprocess.run([sys.executable, *args], cwd=ROOT, timeout=timeout, check=False)
        return Check(name, result.returncode == 0, f"Exit code {result.returncode}")
    except (OSError, subprocess.TimeoutExpired):
        return Check(name, False, "Unable to complete within configured limits.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run actual provider smoke/benchmark and online dependency audit.",
    )
    parser.add_argument(
        "--build",
        action="store_true",
        help="Fetch and rebuild both official-source indexes, then audit them.",
    )
    parser.add_argument(
        "--artifacts-only",
        action="store_true",
        help="Only inspect public artifacts; all unrun gates remain blocked.",
    )
    args = parser.parse_args()
    if args.artifacts_only and (args.live or args.build):
        parser.error("--artifacts-only cannot be combined with --live or --build")
    checks = []
    if args.build:
        checks.append(
            command(
                "CA/NY complete corpus build",
                ["-m", "scripts.build_knowledge", "--state", "all"],
                timeout=1800,
            )
        )
    checks.extend(inspect_artifacts(ROOT))
    checks.append(
        Check(
            "Python runtime",
            sys.version_info[:2] == (3, 11),
            f"Actual runtime {sys.version.split()[0]}; release requires 3.11.",
        )
    )
    if not args.artifacts_only:
        checks.extend(
            [
                command("Pinned local environment", ["scripts/check_env.py"]),
                command("Installed dependency conflicts", ["-m", "pip", "check"]),
                command("Ruff lint/format", ["tasks.py", "lint"]),
                command("Static type checks", ["tasks.py", "type"]),
                command(
                    "Current official-source counting readiness",
                    ["-m", "scripts.review_source_rules"],
                ),
                command(
                    "Regression + safety coverage",
                    [
                        "-m",
                        "pytest",
                        "-q",
                        "--cov=core/safety",
                        "--cov=rules",
                        "--cov-report=term-missing",
                    ],
                ),
                command("Statewide baseline coverage", ["-m", "scripts.audit_statewide_coverage"]),
                command("End-to-end fixture evaluation", ["-m", "eval.run_e2e"]),
            ]
        )
    else:
        checks.append(Check("Engineering runtime checks", False, "Not run in artifact-only mode."))
    if args.live:
        checks.extend(
            [
                command("Provider connectivity", ["-m", "scripts.llm_smoke_test"], timeout=600),
                command(
                    "Actual local + masked Groq pilot",
                    ["-m", "eval.production_benchmark"],
                    timeout=2400,
                ),
                command(
                    "Actual local corpus / model workflow",
                    ["-m", "eval.run_live_workflow", "--research-provider", "groq"],
                    timeout=1200,
                ),
                command(
                    "Tavily CA public search", ["-m", "scripts.test_web_search", "--state", "CA"]
                ),
                command(
                    "Tavily NY public search", ["-m", "scripts.test_web_search", "--state", "NY"]
                ),
                command("Dependency vulnerability check", ["-m", "pip_audit"], timeout=600),
            ]
        )
    else:
        checks.append(Check("Live provider/extraction/security checks", False, "Run with --live."))
    # An offline program cannot certify legal qualification, security review, or real use.
    checks.append(
        Check(
            "Independent legal, privacy and operational signoff",
            False,
            "External qualified reviewers and representative evaluation are required.",
        )
    )
    lines = [
        "# EvictionShield production release evidence",
        "",
        "Automated checks describe measured readiness, not professional certification.",
        "",
        "| Gate | Status | Detail |",
        "|---|---|---|",
    ]
    for c in checks:
        status = "PASS" if c.passed else "BLOCKED"
        detail = c.detail.replace("|", "/").replace("\n", " ")
        lines.append(f"| {c.name} | {status} | {detail} |")
        print(f"{status}: {c.name} — {c.detail}")
    report = ROOT / "eval/reports/production-release-audit.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Evidence report: eval/reports/production-release-audit.md")
    return int(any(not check.passed for check in checks))


if __name__ == "__main__":
    raise SystemExit(main())

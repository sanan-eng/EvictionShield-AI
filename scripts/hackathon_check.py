"""Offline, read-only hackathon prerequisite audit, not legal approval."""

import argparse
import os
import shutil
import sys
from dataclasses import dataclass
from datetime import date
from importlib.util import find_spec
from pathlib import Path
from typing import Literal

import yaml
from dotenv import load_dotenv

from core.agents.aid import load_directory, source_is_current
from knowledge.index_store import load_index, verify_manifest
from knowledge.schema import load_manifest
from rules.approval import review_blockers
from rules.engine import load_rule

ROOT = Path(__file__).resolve().parents[1]
Status = Literal["PASS", "WARN", "FAIL"]


@dataclass(frozen=True)
class Check:
    """Public status only: no environment values, secrets or tenant records."""

    name: str
    status: Status
    detail: str


def rule_checks(root: Path, today: date) -> list[Check]:
    """Validate production rule schemas while keeping pending review visible."""
    rows: list[Check] = []
    for state in ("CA", "NY"):
        paths = sorted((root / "rules" / state.lower()).glob("*.yaml"))
        if not paths:
            rows.append(Check(f"{state} rules", "FAIL", "No rule module found."))
            continue
        blocked = 0
        invalid = 0
        for path in paths:
            try:
                rule = load_rule(path)
                if rule.state != state or rule.notice_type != path.stem or rule.test_only:
                    raise ValueError("Mismatched or test-only rule in production")
                blocked += bool(review_blockers(rule, today, root=root / "rules"))
            except (OSError, ValueError, yaml.YAMLError):
                invalid += 1
        status: Status = "FAIL" if invalid else "WARN" if blocked else "PASS"
        rows.append(
            Check(
                f"{state} rules",
                status,
                f"{len(paths)} files; {blocked} blocked for review; {invalid} invalid. "
                "Metadata checks are not legal approval.",
            )
        )
    return rows


def corpus_checks(root: Path, *, require_corpus: bool = False) -> list[Check]:
    """Check manifest and index integrity without embedding generation or network."""
    rows: list[Check] = []
    for state in ("CA", "NY"):
        code = state.lower()
        label = f"{state} corpus"
        manifest_path = root / "knowledge" / "sources" / code / "manifest.yaml"
        index = root / "knowledge" / "index" / code
        try:
            manifest = load_manifest(manifest_path)
            if manifest.state != state:
                raise ValueError("Manifest state mismatch")
        except (OSError, ValueError, yaml.YAMLError):
            rows.append(Check(label, "FAIL", "Source manifest missing or invalid."))
            continue
        if not (index / "catalog.json").is_file():
            rows.append(
                Check(
                    label,
                    "FAIL" if require_corpus else "WARN",
                    f"Index missing; run scripts.build_knowledge --state {state}.",
                )
            )
            continue
        try:
            catalog, chunks, _ = load_index(index)
            if catalog.state != state:
                raise ValueError("Index state mismatch")
            verify_manifest(catalog, chunks, manifest_path)
        except (OSError, ValueError, TypeError, ImportError, RuntimeError, yaml.YAMLError):
            rows.append(Check(label, "FAIL", "Index corrupt, stale or incompatible; rebuild."))
            continue
        failed = len(catalog.failed_sources)
        rows.append(
            Check(
                label,
                "WARN" if failed else "PASS",
                f"{len(chunks)} passages; {failed} failed sources; built {catalog.built_on}. "
                "Legal review pending; retrieval runtime not exercised by this audit.",
            )
        )
    return rows


def aid_checks(root: Path, today: date) -> list[Check]:
    """Check public directory freshness without contacting any provider."""
    rows = []
    for state in ("CA", "NY", "US"):
        try:
            directory = load_directory(root / "data" / "legal_aid" / f"{state.lower()}.yaml")
            if directory.state != state:
                raise ValueError("Directory state mismatch")
            current = sum(source_is_current(entry, today) for entry in directory.entries)
            stale = len(directory.entries) - current
            status: Status = "FAIL" if not current else "WARN" if stale else "PASS"
            rows.append(
                Check(
                    f"{state} legal aid",
                    status,
                    f"{current} current source-checked; {stale} pending/stale. "
                    "Availability and eligibility not checked.",
                )
            )
        except (OSError, ValueError, yaml.YAMLError):
            rows.append(Check(f"{state} legal aid", "FAIL", "Directory missing or invalid."))
    return rows


def environment_checks() -> list[Check]:
    """Check module availability and local executables, not runtime connectivity."""
    modules = (
        "streamlit",
        "langgraph",
        "pydantic",
        "fitz",
        "PIL",
        "numpy",
        "yaml",
        "holidays",
        "faiss",
        "rank_bm25",
        "sentence_transformers",
        "docx",
        "reportlab",
        "pytest",
        "requests",
    )
    missing = [name for name in modules if find_spec(name) is None]
    rows = [
        Check(
            "Python",
            "PASS" if sys.version_info[:2] == (3, 11) else "FAIL",
            f"{sys.version_info.major}.{sys.version_info.minor}; Python 3.11 required.",
        ),
        Check(
            "Runtime and test modules",
            "FAIL" if missing else "PASS",
            "Missing: " + ", ".join(missing) if missing else "Required imports available.",
        ),
    ]
    detectors = [
        ("Tesseract", os.getenv("TESSERACT_CMD", ""), "tesseract"),
    ]
    for name, configured, executable in detectors:
        found = shutil.which(configured or executable) is not None
        rows.append(
            Check(
                name,
                "PASS" if found else "WARN",
                "Executable found." if found else "Configure before OCR scenarios.",
            )
        )
    poppler = os.getenv("POPPLER_PATH", "")
    suffix = ".exe" if os.name == "nt" else ""
    found = all(
        shutil.which(str(Path(poppler) / (name + suffix)) if poppler else name)
        for name in ("pdfinfo", "pdftoppm")
    )
    rows.append(
        Check(
            "Poppler",
            "PASS" if found else "WARN",
            "Executables found." if found else "Configure for workflows requiring Poppler.",
        )
    )
    rows.append(
        Check(
            "Ollama",
            "PASS"
            if os.getenv("OLLAMA_MODEL")
            or (os.getenv("LLM_PROVIDER", "ollama") == "ollama" and os.getenv("LLM_MODEL"))
            else "WARN",
            "Configuration only; run the LLM smoke test for connectivity.",
        )
    )
    enabled = os.getenv("WEB_SEARCH_ENABLED", "").lower() in {"1", "true", "yes"}
    rows.append(
        Check(
            "Tavily",
            "PASS" if enabled and os.getenv("TAVILY_API_KEY") else "WARN",
            "Configuration only; live search is optional and not contacted.",
        )
    )
    return rows


def report(rows: list[Check]) -> str:
    """Summarize prerequisites without claiming a production release."""
    counts = {
        status: sum(row.status == status for row in rows) for status in ("PASS", "WARN", "FAIL")
    }
    lines = [
        "# Phase 11 — hackathon prerequisite audit",
        "",
        f"Local audit date: {date.today()}",
        f"PASS {counts['PASS']} | WARN {counts['WARN']} | FAIL {counts['FAIL']}",
        "",
        "| Check | Status | Detail |",
        "|---|---|---|",
    ]
    lines.extend(f"| {row.name} | {row.status} | {row.detail} |" for row in rows)
    lines += [
        "",
        "This is a prerequisite audit, not an end-to-end test result or legal approval.",
        "Run offline E2E, pytest, provider smoke tests and "
        "the manual Streamlit rehearsal separately.",
        "Production release is not certified; pending rule values must stay unavailable.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    """Run local audits and save the aggregate report; no model or network calls."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--require-corpus", action="store_true", help="Treat missing CA/NY indexes as failures."
    )
    args = parser.parse_args()
    load_dotenv(ROOT / ".env", override=False)
    today = date.today()
    rows = [
        *environment_checks(),
        *rule_checks(ROOT, today),
        *corpus_checks(ROOT, require_corpus=args.require_corpus),
        *aid_checks(ROOT, today),
    ]
    text = report(rows)
    reports = ROOT / "eval" / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "hackathon-readiness.md").write_text(text, encoding="utf-8")
    print(text)
    print("Report saved: eval/reports/hackathon-readiness.md")
    return int(any(row.status == "FAIL" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())

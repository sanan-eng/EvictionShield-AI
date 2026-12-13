"""Scaffold tests; no network or legal logic."""

from pathlib import Path

from scripts.check_env import executable

ROOT = Path(__file__).resolve().parents[1]


def test_scaffold() -> None:
    for name in (
        "app",
        "core/agents",
        "core/llm/providers",
        "core/safety",
        "rules/ca",
        "rules/ny",
        "knowledge/sources",
        "knowledge/ingest",
        "knowledge/index",
        "data/legal_aid",
        "eval",
        "docs/ARCHITECTURE.md",
        "CLAUDE.md",
        "LICENSE",
        "requirements.txt",
        "requirements-dev.txt",
        ".env.example",
    ):
        assert (ROOT / name).exists(), name


def test_missing_executable(tmp_path: Path) -> None:
    assert not executable("missing", str(tmp_path / "missing"))

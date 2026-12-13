"""Heuristic source secret scan; never report matched values or read private sessions."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(
    r"(?:gsk_[A-Za-z0-9]{30,}|sk-or-v1-[a-f0-9]{40,}|AIza[A-Za-z0-9_-]{35}|"
    r"tvly-[A-Za-z0-9_-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"
)
PRIVATE_DIRS = {".venv", ".git", "private_sessions", "private", "uploads", "logs"}
CACHE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "htmlcov", ".idea"}
TEXT_SUFFIXES = {".py", ".yaml", ".yml", ".json", ".md", ".toml", ".txt"}


def is_private(path: Path) -> bool:
    """Identify local-only data by path; .env.example is safe to scan."""
    return (
        bool(PRIVATE_DIRS.intersection(path.parts))
        or (path.name.startswith(".env") and path.name != ".env.example")
        or path.name == "secrets.toml"
        or path.suffix in {".db", ".sqlite", ".sqlite3", ".eshield"}
    )


def tracked_paths(root: Path) -> list[Path] | None:
    """Check Git's index without reading any local configuration or secret contents."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=root,
            capture_output=True,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    return [Path(p) for p in result.stdout.decode("utf-8", errors="replace").split("\0") if p]


def scan(root: Path, tracked: list[Path] | None) -> list[str]:
    """Flag tracked private paths and inspect text source, excluding private files."""
    hits = {p.as_posix() for p in tracked or [] if is_private(p)}
    # Prune virtualenvs, caches, private files and generated public index blobs.
    import os

    for folder, dirs, files in os.walk(root):
        dirs[:] = [
            d
            for d in dirs
            if d not in PRIVATE_DIRS | CACHE_DIRS
            and not (Path(folder).relative_to(root).parts == ("knowledge", "index"))
        ]
        for filename in files:
            path = Path(folder) / filename
            rel = path.relative_to(root)
            if (
                is_private(rel)
                or filename == "security_check.py"
                or path.is_symlink()
                or path.suffix not in TEXT_SUFFIXES
            ):
                continue
            try:
                if path.stat().st_size <= 2_000_000 and PATTERN.search(
                    path.read_text(encoding="utf-8", errors="replace")
                ):
                    hits.add(rel.as_posix())
            except OSError:
                hits.add(rel.as_posix() + " (unreadable)")
    return sorted(hits)


def main() -> int:
    """Return nonzero on potential secrets or accidentally tracked private files."""
    tracked = tracked_paths(ROOT)
    hits = scan(ROOT, tracked)
    print("Potential secret/private files:", ", ".join(hits) if hits else "none detected")
    if tracked is None:
        print("WARN: Git tracking not checked (no repository or Git unavailable).")
    print("Heuristic scan only; not a dependency or comprehensive security audit.")
    return int(bool(hits))


if __name__ == "__main__":
    raise SystemExit(main())

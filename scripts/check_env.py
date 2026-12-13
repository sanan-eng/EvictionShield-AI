"""Diagnose local prerequisites without contacting LLM providers."""

import os
import shutil
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check_packages() -> int:
    """Check exact direct dependency pins in both requirements files."""
    errors = 0
    for filename in ("requirements.txt", "requirements-dev.txt"):
        for line in (ROOT / filename).read_text(encoding="utf-8").splitlines():
            if "==" not in line or line.startswith("#"):
                continue
            name, expected = line.split("==", 1)
            try:
                actual = metadata.version(name)
            except metadata.PackageNotFoundError:
                actual = "missing"
            if not (actual == expected or name.lower() == "torch" and actual == expected + "+cpu"):
                print(f"FAIL {name}: {actual}; expected {expected}")
                errors += 1
    if errors:
        print("Fix: python tasks.py install (inside Python 3.11 .venv)")
    else:
        print("OK: pinned direct dependencies")
    return errors


def executable(name: str, override: str = "") -> bool:
    """Check an explicit executable path or search PATH."""
    return bool(shutil.which(override or name))


def main() -> int:
    """Return nonzero for missing mandatory prerequisites."""
    errors = 0
    if sys.version_info[:2] != (3, 11):
        print(f"FAIL Python {sys.version.split()[0]}; select Python 3.11 in PyCharm.")
        errors += 1
    else:
        print("OK: Python 3.11")
    errors += check_packages()
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("WARN: .env cannot be loaded until python-dotenv is installed.")
    else:
        load_dotenv(ROOT / ".env", override=False)
    demo = os.getenv("DEMO_MODE", "false").lower() in {"1", "true", "yes"}
    print(f"Demo mode: {demo}")
    if executable("tesseract", os.getenv("TESSERACT_CMD", "")):
        print("OK: Tesseract executable found")
    else:
        print("WARN: Install Tesseract and set TESSERACT_CMD to its executable path.")
    poppler = os.getenv("POPPLER_PATH", "")
    suffix = ".exe" if os.name == "nt" else ""
    if all(
        executable(n, str(Path(poppler) / (n + suffix)) if poppler else "")
        for n in ("pdftoppm", "pdfinfo")
    ):
        print("OK: Poppler executables found")
    else:
        print("WARN: Install Poppler and set POPPLER_PATH to its bin directory.")
    providers = {
        "groq": "GROQ_API_KEY",
        "gemini": "GEMINI_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }
    selected = os.getenv("LLM_PROVIDER", "ollama").lower()
    for provider, key in providers.items():
        print(f"{provider}: {'key configured' if os.getenv(key) else 'no key'}")
    print("ollama: endpoint configured (server/model availability not tested)")
    print(f"Selected provider: {selected}")
    if selected not in {*providers, "ollama"}:
        print("FAIL: Set LLM_PROVIDER to groq, gemini, openrouter or ollama.")
        errors += 1
    elif not demo and selected in providers and not os.getenv(providers[selected]):
        print(f"FAIL: Set {providers[selected]} in .env or enable DEMO_MODE.")
        errors += 1
    print(f"Environment check: {errors} mandatory issue(s).")
    return int(errors > 0)


if __name__ == "__main__":
    raise SystemExit(main())

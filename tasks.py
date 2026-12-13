"""Cross-platform project commands, invoked from the repository root."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    """Run a named development task."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "task", choices=["install", "lint", "type", "test", "run", "eval", "release"]
    )
    task = parser.parse_args().task
    commands = {
        "install": [["-m", "pip", "install", "-r", "requirements-dev.txt"]],
        "lint": [["-m", "ruff", "check", "."], ["-m", "ruff", "format", "--check", "."]],
        "type": [["-m", "mypy"]],
        "test": [["-m", "pytest"]],
        "run": [["-m", "streamlit", "run", "app/main.py"]],
        "release": [["-m", "scripts.release_audit"]],
        "eval": [["-m", "eval.run_eval"], ["-m", "eval.run_e2e"]],
    }
    if task == "eval" and not (ROOT / "eval/run_eval.py").exists():
        print("Evaluation runner is not implemented in Phase 0.")
        return 1
    if task == "install" and sys.version_info[:2] != (3, 11):
        print("Select Python 3.11 in your project virtualenv before installing.")
        return 1
    if task == "install" and sys.platform != "darwin":
        commands["install"].insert(
            0,
            [
                "-m",
                "pip",
                "install",
                "torch==2.6.0",
                "--index-url",
                "https://download.pytorch.org/whl/cpu",
            ],
        )
    for command in commands[task]:
        result = subprocess.run([sys.executable, *command], cwd=ROOT, check=False)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

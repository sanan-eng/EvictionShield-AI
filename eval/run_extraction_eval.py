"""Evaluate actual extraction against synthetic ground truth, not scripted answers."""

import json
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

from core.agents.document import analyze_notice
from core.documents.extractor import extract
from core.llm.gateway import from_env
from core.state import NoticeFacts


def main() -> int:
    load_dotenv()
    try:
        gateway = from_env()
    except Exception:
        print("Configure an LLM provider in .env before running extraction evaluation.")
        return 1
    root = Path(__file__).resolve().parent / "notices"
    correct: Counter[str] = Counter()
    total: Counter[str] = Counter()
    failures = 0
    for file in sorted(root.glob("*.json")):
        record = json.loads(file.read_text(encoding="utf-8"))
        expected = NoticeFacts.model_validate(record["facts"]).model_dump(mode="json")
        fields = list(record["facts"])
        total.update(fields)
        try:
            actual = analyze_notice(
                extract(root / record["file"]), gateway, synthetic=True
            ).model_dump(mode="json")
            correct.update(k for k in fields if actual[k] == expected[k])
        except Exception as exc:
            failures += 1
            print(f"{file.stem}: {type(exc).__name__}")
    for key in sorted(total):
        print(f"{key}: {correct[key]}/{total[key]} ({correct[key] / total[key]:.1%})")
    print(f"Failed documents: {failures}")
    return int(bool(failures) or not total)


if __name__ == "__main__":
    raise SystemExit(main())

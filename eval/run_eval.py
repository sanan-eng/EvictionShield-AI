"""Run synthetic arithmetic, refusal, citation and optional live extraction evaluation."""

import argparse
import json
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path
from time import perf_counter

import yaml
from dotenv import load_dotenv

from core.agents.document import analyze_notice
from core.agents.planner import planner
from core.documents.extractor import extract
from core.llm.gateway import from_env
from core.safety.citations import validate_claims
from core.safety.schemas import Claim
from core.state import CaseState, Jurisdiction, NoticeFacts, RawInput
from eval.metrics import accuracy, ratio
from rules.engine import compute

ROOT = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-extraction", action="store_true")
    args = parser.parse_args()
    load_dotenv()
    correct, total = Counter(), Counter()
    times = []
    failures = 0
    if args.live_extraction:
        try:
            gateway = from_env()
        except Exception:
            gateway = None
            failures += 1
        for path in sorted((ROOT / "notices").glob("*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            expected = NoticeFacts.model_validate(record["facts"]).model_dump(
                mode="json", exclude={"confidence"}
            )
            start = perf_counter()
            try:
                actual = (
                    analyze_notice(
                        extract(ROOT / "notices" / record["file"]), gateway, synthetic=True
                    ).model_dump(mode="json")
                    if gateway
                    else {}
                )
            except Exception:
                actual = {}
                failures += 1
            accuracy(expected, actual, correct, total)
            times.append(perf_counter() - start)
    deadline_hits = refusal_hits = 0
    start = perf_counter()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for state, kind in [("CA", "pay_or_quit"), ("NY", "rent_demand")]:
            facts = NoticeFacts(
                notice_type=kind, service_date=date(2030, 1, 1), delivery_method="personal"
            )
            loc = Jurisdiction(state=state, confidence=1)
            case = CaseState(
                raw_input=RawInput(), facts=facts, jurisdiction=loc, facts_confirmed=True
            )
            refusal_hits += int(planner(case)["deadline"].response_deadline is None)
            target = root / state.lower() / (kind + ".yaml")
            target.parent.mkdir()
            target.write_text(
                yaml.safe_dump(
                    dict(
                        rule_id="TEST-ONLY",
                        state=state,
                        notice_type=kind,
                        period_days=3,
                        day_count="calendar_days",
                        start_counting="day_after_service",
                        delivery_adjustments={
                            "personal": {"add_days": 0, "day_count": "calendar_days"}
                        },
                        source_url="https://example.invalid/test",
                        effective_date="2020-01-01",
                        holiday_calendar="state_us",
                        weekend_days=[5, 6],
                        rollover="none",
                        judicial_closed=[],
                        judicial_open=[],
                        test_only=True,
                    )
                ),
                encoding="utf-8",
            )
            result = compute(
                facts, loc, rules_root=root, as_of=date(2030, 1, 1), allow_test_rules=True
            )
            deadline_hits += int(result.response_deadline == date(2030, 1, 4) and result.synthetic)
    report = validate_claims(
        [
            Claim(sentence="Fixture sentence.", chunk_ids=["a"]),
            Claim(sentence="Invalid reference.", chunk_ids=["b"]),
            Claim(sentence="Missing reference.", chunk_ids=[]),
        ],
        ["a"],
    )
    citation_hits = int(len(report.accepted) == 1 and report.accepted[0].chunk_ids == ["a"]) + len(
        report.removed
    )
    lines = [
        "# v0.1.0 evaluation",
        "",
        "Synthetic fixtures only; not legal validation.",
        "",
        "## Extraction (live model, optional)",
    ]
    lines += [f"- {k}: {ratio(correct[k], total[k])}" for k in sorted(total)] or [
        "- Field accuracy and notice-type accuracy: not measured (offline run)."
    ]
    lines += [
        f"- Extraction failures: {failures}"
        if args.live_extraction
        else "- Extraction not attempted.",
        f"- Mean extraction latency: {sum(times) / len(times):.3f} s"
        if times
        else "- Extraction latency: not measured.",
        "",
        "## Offline component fixtures",
        f"- Deadline exact-match: {ratio(deadline_hits, 2)}",
        f"- Correct refusal (pending production rules): {ratio(refusal_hits, 2)}",
        f"- Citation reference decisions: {ratio(citation_hits, 3)}",
        f"- Component evaluation elapsed: {perf_counter() - start:.3f} s",
        "",
        "Citation checks measure reference validity, not legal entailment. "
        "No end-to-end or live legal accuracy measured.",
    ]
    text = "\n".join(lines) + "\n"
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / ("live.md" if args.live_extraction else "offline.md")).write_text(
        text, encoding="utf-8"
    )
    print(text)
    return int(deadline_hits != 2 or refusal_hits != 2 or citation_hits != 3 or bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())

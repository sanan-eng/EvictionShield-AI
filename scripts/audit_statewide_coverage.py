"""Measure geographic baseline coverage separately from complete legal validation."""

import argparse
from datetime import date
from typing import get_args

from core.state import NoticeType
from rules.approval import review_blockers
from rules.coverage import load_coverage
from rules.engine import load_rule
from rules.source_estimate import source_count
from rules.source_research import load_research
from scripts.demo_source_estimates import sample_case
from scripts.independent_review import ROOT

# Officially published county denominators, not a denominator for all legal rules.
EXPECTED_COUNTIES = {"CA": 58, "NY": 62}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--require-complete",
        action="store_true",
        help="Fail if any substantive topic lacks a signed executable rule",
    )
    args = parser.parse_args()
    now = date.today()
    failures = False
    for state, expected in EXPECTED_COUNTIES.items():
        coverage = load_coverage(state)
        if not coverage or not coverage.current(now):
            print(f"{state}: missing, invalid or stale coverage inventory")
            failures = True
            continue
        categories = {t.notice_type for t in coverage.topics}
        geographic = len(coverage.counties) == expected
        print(
            f"{state}: {len(coverage.counties)}/{expected} county names; "
            f"{len(categories)}/{len(get_args(NoticeType))} recognized categories documented."
        )
        failures |= not geographic or categories != set(get_args(NoticeType))
        for topic in coverage.topics:
            signed = False
            try:
                rule = load_rule(ROOT / state.lower() / f"{topic.notice_type}.yaml")
                signed = (
                    rule.state == state
                    and rule.notice_type == topic.notice_type
                    and not review_blockers(rule, now, root=ROOT)
                )
            except (OSError, ValueError, RuntimeError):
                pass
            count = 0
            if topic.capability == "conditional_count":
                research = load_research(state, topic.notice_type)
                if research:
                    for county in coverage.counties:
                        case = sample_case(state)
                        assert case.facts and case.jurisdiction
                        case.facts.notice_type = topic.notice_type
                        case.jurisdiction.county = county
                        case.jurisdiction.city = "Fictional confirmed location"
                        case.deadline_inputs.review_answers.update(
                            research.estimate_required_answers
                        )
                        result = source_count(case, as_of=now)
                        count += result.counted_date is not None
                failures |= count != expected
            print(
                f"  {topic.notice_type}: {topic.capability}; "
                f"conditional count references {count}/{expected}; "
                f"external review {'accepted' if signed else 'not received'}."
            )
            if args.require_complete and topic.capability != "clarify":
                failures |= not signed
    print("County names and reference calculations do not establish complete coverage of law.")
    print(
        "City ordinances, special housing, court procedures, all service methods and "
        "individual applicability are NOT certified."
    )
    return int(failures)


if __name__ == "__main__":
    raise SystemExit(main())

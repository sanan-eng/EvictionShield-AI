"""Audit curated source-count data; never certify legal applicability or approve rules."""

import argparse
from datetime import date

from rules.source_estimate import source_count
from scripts.demo_source_estimates import sample_case


def main() -> int:
    """Exercise each bundled reference case against current local source freshness."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", choices=("CA", "NY", "all"), default="all")
    args = parser.parse_args()
    failed = False
    ready = 0
    now = date.today()
    for state in ("CA", "NY") if args.state == "all" else (args.state,):
        # Fixed fictional fixtures are not user records. Source count enforces actual freshness.
        result = source_count(sample_case(state), as_of=now)
        expected = date(2026, 12, 16 if state == "CA" else 23)
        if result.counted_date == expected:
            ready += 1
            print(f"{state}: SOURCE COUNT READY (conditional information only)")
            print(f"  Calendar through {result.calendar_through}; {len(result.sources)} sources.")
        else:
            failed = True
            print(f"{state}: SOURCE COUNT BLOCKED")
            for blocker in result.blockers:
                print("  -", blocker)
            if not result.blockers:
                print("  - Reference arithmetic did not match.")
    print(f"{ready} source-count reference case(s) ready.")
    print("No legal approval is granted; no actual tenant deadline is established.")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

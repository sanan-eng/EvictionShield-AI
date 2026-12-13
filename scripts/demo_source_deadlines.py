"""Print offline examples using researched official-source counting methods."""

import argparse

from rules.source_research import WARNING, illustrate, load_research


def main() -> int:
    """Display bounded source-backed arithmetic without a case deadline."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", choices=("CA", "NY", "ALL"), default="ALL")
    args = parser.parse_args()
    for state in ("CA", "NY") if args.state == "ALL" else (args.state,):
        rule = load_research(state)
        if rule is None:
            print(f"{state}: research unavailable")
            return 1
        print(f"\n{WARNING}\n{rule.title}\n{rule.summary}\n{rule.scope}")
        print(f"Calendar: {rule.calendar_scope}")
        for example in rule.examples:
            result = illustrate(rule, example)
            print(f"\n{example} (fictional service {result.fictional_service_date}):")
            if result.refusal:
                print("  No illustration: " + result.refusal)
            else:
                print(f"  Illustrative final counted day: {result.illustration_date}")
                for step in result.calculation_steps:
                    print("  " + step)
        print("\nOfficial sources (research only):")
        for source in rule.sources:
            print(f"  {source.url} | {source.section} | {source.retrieved} | {source.access}")
        print("Production review pending:")
        for item in rule.pending:
            print("  - " + item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

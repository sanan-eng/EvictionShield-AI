"""Audit or demonstrate offline directory matching with fictional case context."""

import argparse
from datetime import date

import yaml

from core.agents.aid import ROOT, aid, load_directory, source_is_current
from core.state import CaseState, Jurisdiction, NoticeFacts, RawInput


def audit() -> int:
    """Validate directory integrity and freshness without calling any website."""
    paths = sorted(ROOT.glob("*.yaml"))
    if not paths:
        print("No directory files found.")
        return 1
    count = invalid = pending = 0
    today = date.today()
    for path in paths:
        try:
            directory = load_directory(path)
            if path.stem.upper() != directory.state:
                raise ValueError("Directory state mismatch")
        except (ValueError, OSError, yaml.YAMLError):
            print(f"{path.name}: INVALID")
            invalid += 1
            continue
        available = sum(source_is_current(entry, today) for entry in directory.entries)
        unavailable = len(directory.entries) - available
        count += available
        pending += unavailable
        print(f"{directory.state}: {available} current source-checked; {unavailable} pending/stale")
    print(f"Directory audit: {count} current; {pending} pending/stale; {invalid} invalid.")
    print("Offline metadata check only; contact providers to confirm availability.")
    return int(bool(invalid or pending))


def main() -> int:
    """Run a synthetic location match; never send user data or contact an organization."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--state", type=str.upper)
    parser.add_argument("--county")
    parser.add_argument("--city")
    parser.add_argument(
        "--urgent", action="store_true", help="Simulate a summons and prioritize prompt contacts."
    )
    parser.add_argument(
        "--unconfirmed",
        action="store_true",
        help="Simulate an unconfirmed location; only general navigation appears.",
    )
    args = parser.parse_args()
    if args.audit:
        return audit()
    if (
        not args.state
        or len(args.state) != 2
        or not args.state.isascii()
        or not args.state.isalpha()
    ):
        parser.error("Provide --state CA, --state NY, another two-letter state, or --audit")
    case = CaseState(
        raw_input=RawInput(),
        facts=NoticeFacts(notice_type="petition_summons" if args.urgent else "unknown"),
        facts_confirmed=not args.unconfirmed,
        jurisdiction=Jurisdiction(
            state=args.state,
            county=args.county,
            city=args.city,
            confidence=1.0,
        ),
    )
    print("Synthetic location example; listed public resources are real, not fictional.")
    resources = aid(case)["aid"]
    for i, item in enumerate(resources, start=1):
        print(f"\n{i}. {item.name}")
        print(f"   {item.coverage or 'General navigation'}")
        if item.description:
            print(f"   {item.description}")
        if item.phone:
            print(f"   Phone: {item.phone}")
        if item.contact_instructions:
            print(f"   Contact: {item.contact_instructions}")
        if item.eligibility:
            print(f"   Eligibility: {item.eligibility}")
        if item.url:
            print(f"   Website: {item.url}")
        if item.source_checked_on:
            print(f"   Public sources checked: {item.source_checked_on}")
        for url in item.source_urls:
            print(f"   Source: {url}")
    print(f"\n{len(resources)} resources. No provider contacted. No eligibility decision made.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

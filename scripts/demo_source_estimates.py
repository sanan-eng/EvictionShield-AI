"""Exercise the conditional count on fictional, fixed reference inputs only."""

import argparse
from datetime import date

from core.state import CaseState, DeadlineInputs, Jurisdiction, NoticeFacts, RawInput
from rules.source_estimate import source_count

REFERENCE_DATE = date(2026, 12, 13)


def sample_case(state: str) -> CaseState:
    """Fictional examples, not real tenant notices or reviewer approval."""
    ca = state == "CA"
    location = "Los Angeles" if ca else "New York"
    return CaseState(
        raw_input=RawInput(),
        facts=NoticeFacts(
            notice_type="pay_or_quit" if ca else "rent_demand",
            service_date=date(2026, 12, 11 if ca else 9),
            delivery_method="personal",
            confidence={"notice_type": 1, "service_date": 1, "delivery_method": 1},
        ),
        facts_confirmed=True,
        jurisdiction=Jurisdiction(state=state, county=location, city=location, confidence=1),
        deadline_inputs=DeadlineInputs(
            printed_period_days=3 if ca else 14,
            printed_period_unit="court_days" if ca else "calendar_days",
            printed_deadline=date(2026, 12, 16 if ca else 23),
            review_answers={
                "court_papers_received": "no",
                "service_agrees": "yes",
                "special_housing": "no",
                **(
                    {"ca_payment_details": "yes", "ca_other_charges": "no"}
                    if ca
                    else {"ny_server_owner": "no", "ny_good_cause_notice": "yes"}
                ),
            },
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", choices=("CA", "NY", "all"), default="all")
    args = parser.parse_args()
    failed = False
    for state in ("CA", "NY") if args.state == "all" else (args.state,):
        result = source_count(sample_case(state), as_of=REFERENCE_DATE)
        print(
            f"FICTIONAL REFERENCE {state}: conditional standard counted day: {result.counted_date}"
        )
        print("Not a reviewed legal deadline. Reference assessment date:", REFERENCE_DATE)
        for step in result.calculation_steps:
            print(" ", step)
        for source in result.sources:
            print(f"  {source.section}: {source.url} (retrieved {source.retrieved})")
        for blocker in result.blockers:
            print("  BLOCKED:", blocker)
        failed = failed or result.counted_date != date(2026, 12, 16 if state == "CA" else 23)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

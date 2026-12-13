"""Show optional preparation templates for a fictional case without a legal deadline."""

import argparse
from datetime import date
from decimal import Decimal

from core.agents.drafting import drafting
from core.state import CaseState, DeadlineResult, Jurisdiction, NoticeFacts, RawInput


def main() -> int:
    """Run without network, local models, a corpus or persistent output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", default="CA", choices=["CA", "NY", "TX"])
    parser.add_argument(
        "--notice-type",
        choices=[
            "pay_or_quit",
            "rent_demand",
            "cure_or_quit",
            "no_fault_termination",
            "unknown",
            "petition_summons",
        ],
    )
    args = parser.parse_args()
    notice_type = args.notice_type or ("rent_demand" if args.state == "NY" else "pay_or_quit")
    case = CaseState(
        raw_input=RawInput(),
        facts_confirmed=True,
        facts=NoticeFacts.model_validate(
            {
                "notice_type": notice_type,
                "issue_date": date(2026, 12, 1),
                "service_date": date(2026, 12, 2),
                "delivery_method": "personal",
                "amount_claimed": Decimal("1250.50"),
                "tenant_name": "Fictional Tenant",
                "landlord_name": "Fictional Landlord",
                "property_address": "123 Example Avenue",
            }
        ),
        jurisdiction=Jurisdiction(state=args.state, confidence=1),
        deadline=DeadlineResult(
            calculation_steps=["Synthetic example; no legal date calculated."],
            rule_id="TODO_VERIFY",
            source_url="TODO_VERIFY",
            synthetic=True,
        ),
    )
    print("FICTIONAL DEMO — not a real notice. No legal deadline established.")
    print(f"{args.state} / {notice_type}")
    drafts = drafting(case, demo=True)["drafts"]
    if not drafts:
        print("No drafts: seek legal assistance. No files created.")
        return 0
    print("Seek legal assistance before sending anything. No draft approved.")
    for draft in drafts:
        print(f"\n{draft.title}\n{draft.review_banner}\n{draft.disclaimer}")
        print(f"{draft.verify_warning}\n\n{draft.body}")
    print(f"\n{len(drafts)} unapproved templates. No export or legal approval.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

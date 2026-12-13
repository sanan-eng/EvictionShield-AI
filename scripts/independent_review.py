"""Export public rule dossiers or verify a detached independent legal review.

No notice data, network calls, automatic approval or credential assertions.
"""

import argparse
import json
from datetime import date
from pathlib import Path

from rules.approval import fingerprint, metadata_blockers, review_blockers
from rules.coverage import load_coverage
from rules.engine import load_rule

ROOT = Path(__file__).resolve().parents[1] / "rules"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=str.upper, choices=("CA", "NY"))
    parser.add_argument(
        "--notice",
        required=True,
        choices=("pay_or_quit", "rent_demand", "cure_or_quit", "no_fault_termination"),
    )
    parser.add_argument("--packet", type=Path, help="Write a public review dossier JSON")
    args = parser.parse_args()
    path = ROOT / args.state.lower() / f"{args.notice}.yaml"
    coverage = load_coverage(args.state)
    topic = coverage.topic(args.notice) if coverage else None
    try:
        rule = load_rule(path)
    except (OSError, ValueError, RuntimeError):
        print("No executable candidate. Information-only topic; no legal approval.")
        return 1
    if rule.state != args.state or rule.notice_type != args.notice:
        print("Rule scope mismatch")
        return 1
    now = date.today()
    blockers = review_blockers(rule, now, root=ROOT)
    packet = {
        "format": "EvictionShield public review dossier v1",
        "generated_on": now.isoformat(),
        "rule": rule.model_dump(mode="json"),
        "rule_sha256": fingerprint(rule),
        "metadata_blockers": metadata_blockers(rule, now),
        "independent_review_blockers": blockers,
        "source_inventory": topic.model_dump(mode="json") if topic else None,
        "review_checklist": [
            "Read controlling primary law and operative effective dates.",
            "Check notice subtype, delivery completion, counting and calendar.",
            "Check exceptions, federal/state/local protections and covered locations.",
            "Verify the written rule and test cases independently.",
            "Give a review decision, scope, date and signed version-specific statement.",
        ],
        "warning": "Dossier is not approval; no case deadline calculated.",
    }
    if args.packet:
        args.packet.parent.mkdir(parents=True, exist_ok=True)
        # Avoid overwriting an existing review record.
        with args.packet.open("x", encoding="utf-8") as stream:
            json.dump(packet, stream, indent=2)
        print("Public review dossier:", args.packet)
        return 0
    if blockers:
        print("INDEPENDENT REVIEW PENDING")
        for blocker in blockers:
            print(" -", blocker)
        return 1
    print("TRUSTED EXTERNAL SIGNATURE ACCEPTED — case applicability still requires review")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

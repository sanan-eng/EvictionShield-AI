"""External reviewer utility: sign only a completed, independently reviewed rule.

Run on the reviewer's own machine with their own key. No key generation, trust
enrollment, automatic legal validation, or automatic activation is performed.
"""

import argparse
from datetime import date
from getpass import getpass
from pathlib import Path

import yaml
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from rules.approval import fingerprint, metadata_blockers
from rules.attestation import ReviewStatement, SignedReview
from rules.engine import load_rule


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rule", required=True, type=Path)
    parser.add_argument("--reviewer-id", required=True)
    parser.add_argument("--private-key", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--encrypted-key",
        action="store_true",
        help="Prompt for the key passphrase (never a command-line secret)",
    )
    parser.add_argument(
        "--confirm-independent-review",
        action="store_true",
        help="Attest to the actual review described in the project guide",
    )
    args = parser.parse_args()
    if not args.confirm_independent_review:
        parser.error("Only the actual independent reviewer may attest after completing the review")
    try:
        rule = load_rule(args.rule)
        blockers = metadata_blockers(rule, date.today())
        if blockers:
            print("Cannot sign incomplete rule:", "; ".join(blockers))
            return 1
        assert rule.reviewed_on is not None
        # Explicit prompt only on the reviewer's own machine, key remains in memory.
        password = getpass("Private key passphrase: ").encode() if args.encrypted_key else None
        key = serialization.load_pem_private_key(args.private_key.read_bytes(), password=password)
        if not isinstance(key, Ed25519PrivateKey):
            print("Expected an Ed25519 private key")
            return 1
        statement = ReviewStatement(
            reviewer_id=args.reviewer_id,
            rule_id=rule.rule_id,
            state=rule.state,
            notice_type=rule.notice_type,
            rule_sha256=fingerprint(rule),
            reviewed_on=rule.reviewed_on,
            decision="approve",
            source_text_and_effective_dates_checked=True,
            counting_service_and_calendar_checked=True,
            exceptions_and_local_scope_checked=True,
            independent_review_confirmed=True,
        )
        review = SignedReview(
            statement=statement, signature_hex=key.sign(statement.payload()).hex()
        )
        with args.output.open("x", encoding="utf-8") as stream:
            yaml.safe_dump(review.model_dump(mode="json"), stream)
    except (OSError, ValueError, TypeError):
        print("Signing failed; check rule, key format/passphrase and output file")
        return 1
    print("Detached review saved. A release administrator must verify enrollment and signature.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

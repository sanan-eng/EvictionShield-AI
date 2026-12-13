"""Verify detached independent-review signatures against an administrator trust list.

A signature proves key possession and content integrity, not legal expertise.
The trust-list administrator must authenticate identity, credentials and independence.
"""

import json
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import Field, model_validator

from core.state import Model, NoticeType
from rules.schema import Rule

ROOT = Path(__file__).resolve().parent


class TrustedReviewer(Model):
    """Public enrollment record; private keys must never enter this project."""

    reviewer_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    name: str = Field(min_length=1)
    public_key_hex: str = Field(pattern=r"^[0-9a-f]{64}$")
    states: list[str] = Field(min_length=1)
    credential_reference: str = Field(min_length=1)
    credential_checked_by: str = Field(min_length=1)
    credential_checked_on: date
    valid_through: date
    active: bool = Field(strict=True)

    @model_validator(mode="after")
    def enrollment(self) -> "TrustedReviewer":
        """Enforce separation of signatory and enrollment administrator."""
        if (
            not self.name.strip()
            or not self.credential_reference.strip()
            or not self.credential_checked_by.strip()
            or self.name.strip().casefold() == self.credential_checked_by.strip().casefold()
            or self.credential_checked_on > self.valid_through
            or any(len(s) != 2 or not s.isascii() or not s.isupper() for s in self.states)
        ):
            raise ValueError("Invalid reviewer enrollment")
        return self


class TrustList(Model):
    reviewers: list[TrustedReviewer]

    @model_validator(mode="after")
    def unique_keys(self) -> "TrustList":
        if len({r.reviewer_id for r in self.reviewers}) != len(self.reviewers):
            raise ValueError("Duplicate reviewer ID")
        if len({r.public_key_hex for r in self.reviewers}) != len(self.reviewers):
            raise ValueError("Duplicate reviewer key")
        return self


class ReviewStatement(Model):
    """The exact version-bound statement an external reviewer must sign."""

    format_version: Literal[1] = 1
    reviewer_id: str
    rule_id: str
    state: str
    notice_type: NoticeType
    rule_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewed_on: date
    decision: Literal["approve"]
    source_text_and_effective_dates_checked: Literal[True]
    counting_service_and_calendar_checked: Literal[True]
    exceptions_and_local_scope_checked: Literal[True]
    independent_review_confirmed: Literal[True]

    def payload(self) -> bytes:
        """Canonical, domain-separated bytes signed with Ed25519."""
        encoded = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return b"EvictionShield independent legal rule review v1\n" + encoded.encode("utf-8")


class SignedReview(Model):
    statement: ReviewStatement
    signature_hex: str = Field(pattern=r"^[0-9a-f]{128}$")


def attestation_blockers(rule: Rule, digest: str, as_of: date, *, root: Path = ROOT) -> list[str]:
    """Verify trust, scope, exact content, dates and the detached signature."""
    if rule.test_only:
        return ["TEST-ONLY cannot carry independent approval"]
    folder = root / "reviews"
    path = folder / rule.state.lower() / f"{rule.notice_type}.yaml"
    if not path.is_file():
        return ["Independent signed review not received"]
    try:
        trust = TrustList.model_validate(
            yaml.safe_load((folder / "trusted_reviewers.yaml").read_text(encoding="utf-8"))
        )
        signed = SignedReview.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, yaml.YAMLError):
        return ["Independent review or trust list is invalid"]
    statement = signed.statement
    reviewer = next((r for r in trust.reviewers if r.reviewer_id == statement.reviewer_id), None)
    if (
        not reviewer
        or not reviewer.active
        or rule.state not in reviewer.states
        or rule.reviewed_by != reviewer.name
        or not reviewer.credential_checked_on <= statement.reviewed_on <= as_of
        or as_of > reviewer.valid_through
    ):
        return ["Independent reviewer not enrolled, inactive, out of scope, or expired"]
    if (
        statement.rule_id != rule.rule_id
        or statement.state != rule.state
        or statement.notice_type != rule.notice_type
        or statement.rule_sha256 != digest
        or statement.reviewed_on != rule.reviewed_on
    ):
        return ["Independent review does not match this exact rule version"]
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(reviewer.public_key_hex)).verify(
            bytes.fromhex(signed.signature_hex), statement.payload()
        )
    except (ValueError, InvalidSignature):
        return ["Independent review signature invalid"]
    return []

"""Conservative, local-only preparation of an explicitly reviewable hosted payload."""

import json
import re
from dataclasses import dataclass, field
from hashlib import sha256
from uuid import uuid4

from core.documents.validate_fields import labeled_values, private_label_values
from core.safety.injection import strip_instructions
from core.safety.pii import Redaction, Redactor, RegexDetector

MAX_NOTICE_CHARS = 20_000
MAX_PREVIEW_CHARS = 48_000
# Generic notice vocabulary only: every other word/character (including digits)
# becomes a session-local token. This is deliberately more conservative than NER.
# It enables classification while labeled dates, balances and identifying facts
# are retrieved from the original notice locally, never sent verbatim.
SAFE_WORDS = frozenset(
    """
notice to of the a an and or for from by in on at with without this that you your
is are was were be been being has have had will would may must shall should can
not no if as about pay payment paid rent rental due outstanding unpaid nonpayment
non-payment default balance amount claimed demanded demand arrears overdue
account statement period month months lease agreement tenancy tenant landlord
owner manager property rental premises address name issue issued dated date
service served delivery method personal personally delivered hand substituted
posted post mail mailed cure correct violation breach alleged reason stated
eviction evict quit vacate move leave termination terminate no_fault_termination
no fault petition summons court proceeding hearing complaint case filing
response notice_type pay_or_quit rent_demand cure_or_quit petition_summons unknown
personal_delivery personal_service post_and_mail delivery_method
amount_claimed issue_date service_date tenant_name landlord_name property_address
stated_reason funds received credit receipt records written copy days calendar
business day requested request contact regarding evidence agreement
""".split()
)
_SAFE_PUNCT = frozenset({":", "-", ".", ",", ";", "(", ")", "[", "]", "*", "#", "|"})
_EXTRA_LABELS = (
    "property manager",
    "manager",
    "delivered by",
    "served by",
    "signed by",
    "signature",
    "recipient",
    "occupant",
    "occupant name",
    "tenant names",
    "landlord names",
    "owner name",
    "notice reference",
    "reference number",
    "case number",
    "docket number",
    "index number",
    "account number",
    "phone",
    "telephone",
    "email",
    "mailing address",
    "contact address",
    "date of birth",
    "service date",
    "date served",
    "date of service",
    "served on",
    "issue date",
    "date issued",
    "date of notice",
    "notice dated",
    "requested payment date",
    "amount claimed",
    "amount demanded",
    "amount due",
    "amount",
)


class NoticeMaskDetector:
    """Mask unknown lexical spans, all numeric values, and common PII."""

    def spans(self, text: str) -> list[tuple[int, int]]:
        spans = RegexDetector().spans(text)
        # Group unknown tokens on the same line for compact placeholders.
        offset = 0
        for line in text.splitlines(keepends=True):
            start: int | None = None
            end = 0
            for match in re.finditer(r"\w+|[^\w\s]", line):
                token = match.group()
                safe = token.isascii() and (token.casefold() in SAFE_WORDS or token in _SAFE_PUNCT)
                if safe:
                    if start is not None:
                        spans.append((offset + start, offset + end))
                        start = None
                else:
                    if start is None:
                        start = match.start()
                    end = match.end()
            if start is not None:
                spans.append((offset + start, offset + end))
            offset += len(line)
        return spans


@dataclass(frozen=True, repr=False)
class PreparedFastNotice:
    """Ephemeral, reviewable payload; never serialize the local restoration map."""

    model: str
    _original: str = field(repr=False)
    _redaction: Redaction = field(repr=False)
    _nonce: str = field(default_factory=lambda: uuid4().hex, repr=False)

    @property
    def preview(self) -> str:
        return self._redaction.text

    @property
    def fingerprint(self) -> str:
        """Bind approval to provider/model, masked payload and original local notice."""
        payload = json.dumps(
            ["groq", self.model, self.preview, self._original, self._nonce], ensure_ascii=False
        )
        return sha256(payload.encode("utf-8")).hexdigest()

    @property
    def original(self) -> str:
        return self._original

    @property
    def restoration(self) -> Redaction:
        return self._redaction


def require_masked_preview(prepared: PreparedFastNotice) -> None:
    """Recheck the outbound lexical boundary, token provenance and filtering."""
    preview = prepared.preview
    if not preview.strip() or len(preview) > MAX_PREVIEW_CHARS:
        raise ValueError("Masked notice exceeds the fast-mode budget")
    if strip_instructions(preview) != preview:
        raise ValueError("Masked preview changed under instruction filtering")
    token_pattern = r"\[PII_[a-f0-9]{32}_\d+\]"
    for match in re.finditer(token_pattern, preview):
        if prepared.restoration.restore(match.group()) == match.group():
            raise ValueError("Unknown mask token")
    residual = re.sub(token_pattern, " ", preview)
    for match in re.finditer(r"\w+|[^\w\s]", residual):
        token = match.group()
        if not token.isascii() or (token.casefold() not in SAFE_WORDS and token not in _SAFE_PUNCT):
            raise ValueError("Non-allowlisted notice content")


def prepare_fast_notice(
    text: str, model: str, *, additional: tuple[str, ...] = ()
) -> PreparedFastNotice:
    """Create the exact masked representation locally, without a provider call."""
    if not model or not text.strip() or len(text) > MAX_NOTICE_CHARS:
        raise ValueError("Fast mode requires nonempty notice text within the character budget")
    if len(additional) > 20 or any(len(value) > 500 for value in additional):
        raise ValueError("Too many or overly long extra masks")

    # Give copied text consistent whitespace before both masking and grounding.
    clean = strip_instructions(text.replace("\u00a0", " ").replace("\u202f", " "))
    known = private_label_values(clean)
    for i, value in enumerate(labeled_values(clean, _EXTRA_LABELS)):
        if value.strip():
            known[f"extra_{i}"] = value
    for i, value in enumerate(additional):
        value = value.strip().replace("\u00a0", " ").replace("\u202f", " ")
        if not value or not re.search(re.escape(value), clean, re.I):
            raise ValueError("An added mask was not found in the notice")
        known[f"manual_{i}"] = value

    masked = Redactor(NoticeMaskDetector()).redact(clean, known)
    prepared = PreparedFastNotice(model, clean, masked)
    require_masked_preview(prepared)
    return prepared

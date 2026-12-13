"""Consent-gated Groq extraction on the masked preview only."""

from hmac import compare_digest

from core.agents.document import EXTRACTION_INSTRUCTIONS, ExtractionOutcome, finalize_extraction
from core.llm.gateway import Gateway
from core.safety.fast_preview import PreparedFastNotice, require_masked_preview
from core.state import NoticeFacts

FAST_INSTRUCTIONS = (
    EXTRACTION_INSTRUCTIONS
    + " The notice is deliberately masked. Classify only if the visible evidence supports it. "
    "For masked dates and money use null; local code recovers literal typed fields. "
    "Copy complete placeholders for masked names or address only when explicitly labeled. "
    "Never infer missing information or decode a placeholder."
)


def analyze_fast_notice(
    prepared: PreparedFastNotice, gateway: Gateway, *, approved_fingerprint: str | None
) -> ExtractionOutcome:
    """Require approval for this exact representation and this Groq model.

    Never mark real documents as synthetic or public, never use the public
    research bypass, never cache them, and never fail over to a different provider.
    """
    if not approved_fingerprint or not compare_digest(approved_fingerprint, prepared.fingerprint):
        raise ValueError("Fast extraction requires approval of the current masked preview")
    matches = [
        provider
        for provider in gateway.providers
        if provider.name == "groq" and provider.hosted and provider.model == prepared.model
    ]
    if len(matches) != 1:
        raise ValueError("Approved Groq model is no longer configured")
    require_masked_preview(prepared)
    preview = prepared.preview

    def approved_only(task: str) -> str:
        """The gateway cannot issue a different private prompt through this adapter."""
        if task != preview or not compare_digest(approved_fingerprint, prepared.fingerprint):
            raise ValueError("Unapproved task")
        return preview

    restricted = Gateway(
        matches,
        redact=approved_only,
        sleep=gateway.sleep,
        attempts=gateway.attempts,
    )
    result = restricted.complete(
        preview, NoticeFacts, extraction=True, instructions=FAST_INSTRUCTIONS
    )
    return finalize_extraction(prepared.original, result, prepared.restoration)

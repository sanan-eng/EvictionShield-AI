"""Shared user-facing warnings."""

DISCLAIMER = "Legal information only, not legal advice or representation."
VERIFY_WARNING = "Verify this with qualified legal assistance."
DEMO_WARNING = VERIFY_WARNING + " Synthetic demo only."
DEADLINE_WARNING = VERIFY_WARNING + " Do not rely on an unverified deadline."
DRAFT_WARNING = VERIFY_WARNING + " Review before sending or filing."
PRIVACY_WARNING = "Redaction is best effort; do not share unnecessary personal information."

# Calm, informational copy unless case details indicate a specific concern.
WELCOME_NOTICE = (
    "Review your notice, explore official sources, and prepare your next steps. "
    "Confirm legal deadlines with qualified legal assistance."
)
VERIFIED_DEADLINE_WARNING = "Verify this deadline with qualified legal assistance."
URGENT_DEADLINE_WARNING = (
    VERIFIED_DEADLINE_WARNING + " The calculated date is close or has passed; seek help promptly."
)
COURT_PAPERS_WARNING = (
    "Court papers detected or reported. Contact qualified legal assistance immediately."
)

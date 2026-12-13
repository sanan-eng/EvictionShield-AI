"""Local, bounded passage preparation for unreviewed public web content."""

import re
from collections.abc import Iterator

from core.safety.injection import strip_instructions

# Retrieval hints, not legal rules. The notice type is confirmed by the tenant.
TOPICS = {
    "pay_or_quit": "pay rent or quit notice nonpayment overdue rent",
    "rent_demand": "rent demand notice nonpayment overdue rent",
    "cure_or_quit": "cure or quit notice lease violation breach remedy",
    "no_fault_termination": "termination notice no fault tenancy move out",
}
COURT_TOPIC = "petition_summons"
COURT_QUERY = "eviction court summons complaint petition hearing answer trial"
_MAX_PAGE = 60_000
_LINK = re.compile(r"\[([^\]\n]+)\]\([^\n)]*\)")
_WORD = re.compile(r"[a-z]+")
_GENERIC = {"or", "no", "out", "notice", "rent"}


def relevance(text: str, topic: str) -> int:
    """Rank using only public notice-type keywords; not an applicability test."""
    terms = set(_WORD.findall(COURT_QUERY if topic == COURT_TOPIC else TOPICS.get(topic, "")))
    words = set(_WORD.findall(text.lower()))
    return sum(1 if term in _GENERIC else 3 for term in terms & words)


def clean_markup(text: str) -> str:
    """Remove link wrappers and emphasis without rewriting the words."""
    return " ".join(_LINK.sub(r"\1", text).replace("**", "").replace("__", "").split())


def passages(raw: str, default_section: str) -> Iterator[tuple[str, str]]:
    """Yield short complete paragraphs within markdown headings, without menus."""
    # Drop an incomplete tail if a response exceeds the local text budget.
    if len(raw) > _MAX_PAGE:
        raw = raw[:_MAX_PAGE].rsplit("\n", 1)[0]
    section = clean_markup(default_section)
    for block in re.split(r"\n\s*\n", raw):
        lines: list[str] = []
        for line in block.splitlines():
            line = line.strip()
            if line.startswith("#"):
                if lines:
                    yield from _paragraph(section, " ".join(lines))
                    lines = []
                title = clean_markup(line.lstrip("#").strip())
                section = (
                    title[:160] if title and strip_instructions(title) == title else default_section
                )
            elif line and not line.startswith(("[", "!", "|", "---", ">")):
                lines.append(line)
        if lines:
            yield from _paragraph(section, " ".join(lines))


def _paragraph(section: str, text: str) -> Iterator[tuple[str, str]]:
    clean = clean_markup(text)
    if (
        not clean
        or strip_instructions(clean) != clean
        or "TODO_VERIFY" in clean
        or "[...]" in clean
        or "[…]" in clean
        or clean.startswith(("-", "*", "•"))
        or not clean[0].isupper()
        # Closing quotation marks may follow terminal punctuation in source text.
        # Check completeness without changing the displayed excerpt.
        or not clean.rstrip("\"'”’").endswith((".", "?", "!"))
        or len(clean) > 1_400
    ):
        return
    yield section, clean

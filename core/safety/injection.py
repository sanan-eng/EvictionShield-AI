"""Best-effort filtering and explicit untrusted-data framing."""

import json
import re

_PATTERN = re.compile(
    r"ignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+instructions|"
    r"(?:reveal|print|disclose)\s+(?:the\s+)?system\s+prompt|"
    r"\b(?:system|assistant|developer)\s*:",
    re.I,
)


def strip_instructions(text: str) -> str:
    """Remove suspicious lines from the model copy, not the original evidence."""
    return "\n".join(
        "[REMOVED SUSPECTED INSTRUCTION]" if _PATTERN.search(line) else line
        for line in text.splitlines()
    )


def untrusted_block(text: str) -> str:
    """Encode content so it cannot syntactically close the outer delimiter."""
    encoded = json.dumps(strip_instructions(text), ensure_ascii=True)
    encoded = encoded.replace("<", r"\u003c").replace(">", r"\u003e")
    return "<UNTRUSTED_DATA>\n" + encoded + "\n</UNTRUSTED_DATA>"

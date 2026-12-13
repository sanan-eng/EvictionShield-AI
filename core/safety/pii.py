"""Session-local, replaceable PII detection. Never serialize the restoration map."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol
from uuid import uuid4


class Detector(Protocol):
    """Extension point for a future Presidio adapter."""

    def spans(self, text: str) -> list[tuple[int, int]]:
        """Return character offsets of sensitive values."""
        ...


class RegexDetector:
    """Best-effort US contact and labeled case-number detection."""

    def spans(self, text: str) -> list[tuple[int, int]]:
        """Find common contact and case identifiers."""
        patterns = (
            r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
            r"(?<!\w)(?:\+1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\w)",
            r"\b\d{1,6}\s+(?:[\w.-]+\s+){1,6}(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Boulevard|Blvd)\b[^\n,]*",
            r"\b(?:case|index|docket)\s*(?:number|no\.?|#|:)\s*[:#]?\s*([A-Z0-9][A-Z0-9/-]*)",
        )
        return [
            m.span(1) if m.lastindex else m.span()
            for p in patterns
            for m in re.finditer(p, text, re.IGNORECASE)
        ]


@dataclass(repr=False)
class Redaction:
    """Local result; restoration must only occur after hosted processing."""

    text: str
    _values: dict[str, str] = field(repr=False)

    def restore(self, text: str) -> str:
        """Restore only exact tokens generated for this session."""
        return re.sub(
            r"\[PII_[a-f0-9]{32}_\d+\]", lambda m: self._values.get(m.group(), m.group()), text
        )


class Redactor:
    """Combine known fields with a pluggable detector."""

    def __init__(self, detector: Detector | None = None) -> None:
        self.detector = detector or RegexDetector()

    def redact(self, text: str, known_fields: Mapping[str, str | None] | None = None) -> Redaction:
        """Redact known values and detected spans, merging overlaps."""
        spans = self.detector.spans(text)
        for value in (known_fields or {}).values():
            if value and value.strip():
                spans.extend(m.span() for m in re.finditer(re.escape(value), text, re.I))
        merged: list[tuple[int, int]] = []
        for start, end in sorted(spans):
            if not 0 <= start < end <= len(text):
                raise ValueError("Invalid detector span")
            if merged and start < merged[-1][1]:
                merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            else:
                merged.append((start, end))
        nonce = uuid4().hex
        values: dict[str, str] = {}
        parts = []
        cursor = 0
        for i, (start, end) in enumerate(merged):
            token = f"[PII_{nonce}_{i}]"
            values[token] = text[start:end]
            parts.extend((text[cursor:start], token))
            cursor = end
        parts.append(text[cursor:])
        return Redaction("".join(parts), values)

"""Conservative JSON repair: strip markdown fences, never invent fields."""

import re


def repair(text: str) -> str:
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, re.S | re.I)
    return match.group(1) if match else text.strip()

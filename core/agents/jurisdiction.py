"""Synthetic jurisdiction agent."""

from pathlib import Path
from typing import Any

from core.state import CaseState, Jurisdiction


def jurisdiction(state: CaseState) -> dict[str, Any]:
    """Resolve a fixture location."""
    code = {"ny": "NY", "unsupported": "TX"}.get(state.raw_input.scenario, "CA")
    return {"jurisdiction": Jurisdiction(state=code, confidence=0.99)}


def resolve_address(address: str, table: "Path | None" = None) -> Jurisdiction:
    """Resolve only unique local ZIP matches; never guess ambiguous locations."""
    import csv
    import re
    from pathlib import Path

    path = table or Path(__file__).resolve().parents[2] / "data/jurisdictions/zip.csv"
    match = re.search(r"\b(\d{5})(?:-\d{4})?\s*$", address)
    if not match:
        raise ValueError("What is the property ZIP code?")
    with path.open(encoding="utf-8", newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["zip"] == match.group(1)]
    if len(rows) != 1:
        raise ValueError(
            "Please confirm the property state, county and city; ZIP is missing "
            "or ambiguous in lookup."
        )
    row = rows[0]
    state = re.search(r"\b([A-Z]{2})\s+\d{5}", address)
    if state and state.group(1) != row["state"]:
        raise ValueError("Please confirm the property state; address conflicts with ZIP lookup.")
    return Jurisdiction(
        state=row["state"],
        county=row["county"],
        city=row["city"],
        confidence=0.79,
        local_rules_flags=["TODO_VERIFY_LOCAL_RULES", "CONFIRM_LOCATION"],
    )

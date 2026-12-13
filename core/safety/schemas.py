"""Strict contracts for model-generated claims."""

from pydantic import BaseModel, ConfigDict, Field


class StrictOutput(BaseModel):
    """Reject unknown fields and coercion; suppress input in error strings."""

    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Claim(StrictOutput):
    """One sentence with retrieved chunk identifiers."""

    sentence: str = Field(min_length=1)
    chunk_ids: list[str] = Field(default_factory=list)

"""Validated offline directory of public referral resources."""

from datetime import date
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

Kind = Literal["legal_aid", "tenant_hotline", "referral_directory", "court_self_help"]
NoticeType = Literal[
    "pay_or_quit",
    "cure_or_quit",
    "no_fault_termination",
    "rent_demand",
    "petition_summons",
    "unknown",
]


class Entry(BaseModel):
    """A source-checked referral, not a determination of legal eligibility."""

    model_config = ConfigDict(extra="forbid")
    resource_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1)
    url: HttpUrl | None = None
    kind: Kind = "referral_directory"
    counties: list[str] = Field(default_factory=list)
    cities: list[str] = Field(default_factory=list)
    notice_types: list[NoticeType] = Field(default_factory=list)
    coverage: str | None = None
    description: str | None = None
    eligibility: str | None = None
    phone: str | None = Field(default=None, pattern=r"^(?:[0-9]{3}|[0-9]{3}-[0-9]{3}-[0-9]{4})$")
    contact_instructions: str | None = None
    urgent: bool = False
    source_urls: list[HttpUrl] = Field(default_factory=list)
    source_checked_on: date | None = None
    # Legacy field can remain on pending entries, but is not a source check.
    reviewed_on: date | None = None
    status: Literal["source_checked", "TODO_VERIFY"] = "TODO_VERIFY"

    @model_validator(mode="after")
    def validate_source_checked(self) -> "Entry":
        """Require provenance for every displayable entry."""
        if self.status == "source_checked":
            required = (
                self.resource_id,
                self.name,
                self.coverage,
                self.description,
                self.eligibility,
                self.contact_instructions,
            )
            if not all(value and value.strip() for value in required):
                raise ValueError("Source-checked entries require descriptive and intake fields")
            if not self.url or not self.source_checked_on or not self.source_urls:
                raise ValueError("Source-checked entries require URL, provenance and check date")
            if self.url not in self.source_urls:
                raise ValueError("The contact URL must be included among the checked sources")
            if "TODO_VERIFY" in self.model_dump_json():
                raise ValueError("Source-checked entry contains TODO_VERIFY")
            if any(not value.strip() for value in self.counties + self.cities):
                raise ValueError("Empty location labels are not allowed")
        return self


class Directory(BaseModel):
    """Validated state catalog; US is reserved for nationwide navigation."""

    model_config = ConfigDict(extra="forbid")
    state: str = Field(pattern=r"^[A-Z]{2}$")
    allowed_domains: list[str] = Field(default_factory=list)
    entries: list[Entry]

    @model_validator(mode="after")
    def validate_directory(self) -> "Directory":
        ids = [entry.resource_id for entry in self.entries if entry.resource_id is not None]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate resource ID")
        for entry in self.entries:
            if entry.status != "source_checked":
                continue
            if self.state == "US" and (entry.counties or entry.cities):
                raise ValueError("Nationwide fallback must not have local restrictions")
            for url in [entry.url, *entry.source_urls]:
                if url is None:
                    raise ValueError("Missing checked URL")
                parts = urlsplit(str(url))
                if (
                    parts.scheme != "https"
                    or parts.hostname not in self.allowed_domains
                    or parts.username is not None
                    or parts.password is not None
                    or parts.port not in (None, 443)
                ):
                    raise ValueError("Directory URL outside trusted HTTPS domains")
        return self

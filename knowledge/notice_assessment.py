"""Offline research snapshots and factual review questions, never executable rules."""

import re
from datetime import date
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import yaml
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from core.state import CaseState, NoticeType, ReviewAnswer
from knowledge.schema import load_manifest

ROOT = Path(__file__).resolve().parent / "sources"
MAX_AGE_DAYS = 180  # Research-cache freshness policy, not a legal rule.


class Evidence(BaseModel):
    """Curated, date-stamped research paraphrase; applicability review pending."""

    model_config = ConfigDict(extra="forbid")
    chunk_id: str = Field(pattern=r"^[a-z0-9_]+$")
    source_url: HttpUrl
    authority_level: Literal["statute", "court", "government"]
    section: str = Field(min_length=1)
    retrieved_date: date
    text: str = Field(min_length=1)


class ReviewQuestion(BaseModel):
    """A reported fact, not a legal test or attestation."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9_]+$")
    prompt: str = Field(min_length=1)
    follow_up: str = Field(min_length=1)
    concern_on: list[Literal["yes", "no"]] = Field(min_length=1)
    source_chunk: str | None = None


class Guide(BaseModel):
    """State/topic-bound source snapshot separate from production YAML rules."""

    model_config = ConfigDict(extra="forbid")
    state: str = Field(pattern=r"^[A-Z]{2}$")
    notice_type: NoticeType
    scope: str
    baseline_days: int = Field(ge=1, le=3660)
    baseline_label: str
    baseline_chunk: str
    chunks: list[Evidence] = Field(min_length=1)
    questions: list[ReviewQuestion] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_references(self) -> "Guide":
        ids = {item.chunk_id for item in self.chunks}
        qids = {item.id for item in self.questions}
        if len(ids) != len(self.chunks) or len(qids) != len(self.questions):
            raise ValueError("Duplicate evidence or question identifier")
        if self.baseline_chunk not in ids or any(
            question.source_chunk not in ids for question in self.questions
        ):
            raise ValueError("Missing source reference")
        if qids.intersection(question.id for question in common_questions()):
            raise ValueError("Question conflicts with common question")
        if "TODO_VERIFY" in self.model_dump_json():
            raise ValueError("Incomplete research snapshot")
        return self

    def evidence(self, chunk_id: str) -> Evidence:
        """Resolve a reference only to a source in this exact guide."""
        return next(item for item in self.chunks if item.chunk_id == chunk_id)


def common_questions() -> list[ReviewQuestion]:
    """Collect only non-identifying factual answers, with uncertainty allowed."""
    return [
        ReviewQuestion(
            id="court_papers_received",
            prompt="Have you also received a court summons, petition or hearing notice?",
            follow_up="Locate all court papers and contact qualified legal assistance promptly.",
            concern_on=["yes"],
        ),
        ReviewQuestion(
            id="service_agrees",
            prompt="Do the reported delivery date and method match how you actually received it?",
            follow_up="Check the original notice, envelope and any delivery records.",
            concern_on=["no"],
        ),
        ReviewQuestion(
            id="special_housing",
            prompt=(
                "Is the home rent regulated, subsidized, public housing or another special program?"
            ),
            follow_up="Bring the lease and housing-program documents; ask about local protections.",
            concern_on=["yes"],
        ),
    ]


def load_guide(
    state: str, notice_type: str, *, root: Path = ROOT, as_of: date | None = None
) -> Guide | None:
    """Return current matching local research only; fail closed on invalid sources."""
    if not re.fullmatch(r"[A-Z]{2}", state) or not re.fullmatch(r"[a-z_]{1,40}", notice_type):
        return None
    try:
        folder = root / state.lower()
        guide = Guide.model_validate(
            yaml.safe_load(
                (folder / "assessments" / f"{notice_type}.yaml").read_text(encoding="utf-8")
            )
        )
        manifest = load_manifest(folder / "manifest.yaml")
        if guide.state != state or manifest.state != state or guide.notice_type != notice_type:
            return None
        today = as_of or date.today()
        for chunk in guide.chunks:
            parsed = urlsplit(str(chunk.source_url))
            if (
                parsed.scheme != "https"
                or parsed.hostname not in manifest.allowed_domains
                or parsed.username
                or parsed.password
                or parsed.port not in (None, 443)
                or not 0 <= (today - chunk.retrieved_date).days <= MAX_AGE_DAYS
            ):
                return None
        return guide
    except (OSError, ValueError, yaml.YAMLError):
        return None


def questions_for(guide: Guide | None) -> list[ReviewQuestion]:
    """Always offer common questions; only use topic-specific matched questions."""
    return common_questions() + (guide.questions if guide else [])


def reported_status(question: ReviewQuestion, answer: ReviewAnswer) -> str:
    """Answers are reported facts; none certifies legal compliance."""
    if answer == "unsure":
        return "Still needs information"
    if answer in question.concern_on:
        return "Potential issue to review"
    return "Answer recorded — not legal validation"


def baseline_comparison(case: CaseState, guide: Guide) -> str:
    """Compare only written integers; never convert them to a legal date."""
    if (
        not case.facts_confirmed
        or case.facts is None
        or case.jurisdiction is None
        or case.jurisdiction.state != guide.state
        or case.jurisdiction.confidence < 0.8
        or "CONFIRM_LOCATION" in case.jurisdiction.local_rules_flags
        or case.facts.notice_type != guide.notice_type
        or case.deadline_inputs.printed_period_days is None
        or case.facts.notice_type == "petition_summons"
        or "summons" in case.flags
        or case.deadline_inputs.review_answers.get("court_papers_received") == "yes"
    ):
        return "No applicable written-number comparison available."
    count = case.deadline_inputs.printed_period_days
    if count == guide.baseline_days:
        return "Written number matches the general source number numerically."
    if count < guide.baseline_days:
        return "Written number is smaller than the general source number; ask legal help to check."
    return "Written number is larger than the general source number; ask legal help to check."

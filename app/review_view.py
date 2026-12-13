"""Source-backed questions and explicit blockers for the notice confirmation UI."""

from datetime import date
from pathlib import Path

import streamlit as st

from app.presentation import safe_link
from core.safety.disclaimers import DISCLAIMER
from core.state import CaseState, ReviewAnswer
from knowledge.notice_assessment import (
    Evidence,
    Guide,
    baseline_comparison,
    load_guide,
    questions_for,
    reported_status,
)
from rules.approval import review_blockers
from rules.coverage import load_coverage
from rules.engine import load_rule
from rules.exceptions import RuleError

RULES_ROOT = Path(__file__).resolve().parents[1] / "rules"
ANSWERS: tuple[ReviewAnswer, ...] = ("unsure", "yes", "no")
LABELS = {"unsure": "Not sure", "yes": "Yes", "no": "No"}


def guide_for(case: CaseState) -> Guide | None:
    """Find only state/type-matched research; no source fetch or model call."""
    if case.facts is None or case.jurisdiction is None:
        return None
    if case.facts_confirmed and (
        case.jurisdiction.confidence < 0.8
        or "CONFIRM_LOCATION" in case.jurisdiction.local_rules_flags
    ):
        return None
    if (
        "summons" in case.flags
        or case.deadline_inputs.review_answers.get("court_papers_received") == "yes"
    ):
        return None
    return load_guide(case.jurisdiction.state, case.facts.notice_type)


def rule_metadata_blockers(case: CaseState) -> list[str]:
    """Read the actual review artifacts, never synthesize reviewer approval."""
    if case.facts is None or case.jurisdiction is None:
        return ["Notice type or location not available"]
    try:
        rule = load_rule(
            RULES_ROOT / case.jurisdiction.state.lower() / f"{case.facts.notice_type}.yaml"
        )
        if rule.state != case.jurisdiction.state or rule.notice_type != case.facts.notice_type:
            return ["Rule scope does not match this notice"]
        return review_blockers(rule, date.today())
    except (OSError, ValueError, RuleError):
        return ["No valid local rule module for this notice"]


def _source(evidence: Evidence, *, label: str) -> None:
    st.caption(f"{evidence.section} · source lookup {evidence.retrieved_date.isoformat()}")
    if safe_link(str(evidence.source_url)):
        st.link_button(label, str(evidence.source_url))


def collect_review_answers(case: CaseState) -> dict[str, ReviewAnswer]:
    """Gather factual answers in the existing form; unknown is always permitted."""
    guide = guide_for(case)
    answers: dict[str, ReviewAnswer] = {}
    with st.expander("Check delivery, housing protections and court papers", expanded=True):
        st.caption(
            "Answer only what you know. These answers help prepare a legal review; "
            "they cannot confirm that a rule applies."
        )
        for question in questions_for(guide):
            previous = case.deadline_inputs.review_answers.get(question.id, "unsure")
            answers[question.id] = st.radio(
                question.prompt,
                ANSWERS,
                index=ANSWERS.index(previous),
                format_func=LABELS.__getitem__,
                horizontal=True,
                key=f"review_{question.id}",
            )
            if guide is not None and question.source_chunk is not None:
                evidence = guide.evidence(question.source_chunk)
                _source(evidence, label=f"Source for {question.id.replace('_', ' ')}")
        if guide:
            st.caption(
                f"Jurisdiction-specific questions use the extracted {guide.state} notice type."
            )
        else:
            st.caption("No matching current local source guide. General fact questions are shown.")
        blockers = rule_metadata_blockers(case)
        if blockers:
            st.info(
                "An ordinary source-backed count may be available after confirmation. "
                "Independent legal validation is a separate, higher assurance level."
            )
    return answers


def render_assessment(case: CaseState) -> None:
    """Show research guidance, factual answers and exactly what still needs review."""
    if not case.facts_confirmed:
        return
    guide = guide_for(case)
    answers = case.deadline_inputs.review_answers
    with st.container(border=True):
        st.subheader("Official source assessment and review checklist")
        if guide:
            st.caption("Curated public-source research · case applicability review pending")
            st.text(guide.scope)
            st.markdown(f"**{guide.baseline_days} days — {guide.baseline_label}**")
            evidence = guide.evidence(guide.baseline_chunk)
            st.text(evidence.text)
            _source(evidence, label="Read official notice-period source")
            st.info(
                baseline_comparison(case, guide)
                + " A numeric match does not establish the counting method, valid service, "
                "or the actual legal deadline."
            )
        elif "summons" in case.flags:
            st.warning(
                "Court papers reported. Seek immediate legal assistance; no pre-court estimate."
            )
        else:
            coverage = load_coverage(case.jurisdiction.state) if case.jurisdiction else None
            topic = coverage.topic(case.facts.notice_type) if coverage and case.facts else None
            if coverage and coverage.current(date.today()) and topic:
                st.caption("Statewide information only · individual applicability not determined")
                st.write(topic.summary)
                st.write(topic.unresolved)
                for source in topic.sources:
                    st.link_button(source.section, source.url)
                    st.caption(f"Researched {source.retrieved}")
            else:
                st.info("No current state/type-specific source snapshot is available.")
        for question in questions_for(guide):
            answer = answers.get(question.id, "unsure")
            with st.container(border=True):
                st.text(question.prompt)
                st.caption(
                    f"Reported answer: {LABELS[answer]} · {reported_status(question, answer)}"
                )
                if answer == "unsure" or answer in question.concern_on:
                    st.text(question.follow_up)
                if guide is not None and question.source_chunk is not None:
                    _source(
                        guide.evidence(question.source_chunk),
                        label=f"Review source: {question.id.replace('_', ' ')}",
                    )
        blockers = rule_metadata_blockers(case)
        if blockers:
            with st.expander("What remains for independent legal review"):
                st.write("The software rule must be reviewed independently of your notice facts.")
                for blocker in blockers:
                    st.text(blocker)
        elif not case.deadline_inputs.applicability_confirmed:
            st.warning(
                "Rule metadata is present; qualified help has not confirmed case applicability."
            )
        st.caption(
            "These checks organize the available facts; they do not decide legal validity. "
            "Verify with qualified legal assistance. " + DISCLAIMER
        )

"""Render researched rule facts separately from individual legal calculations."""

import streamlit as st

from app.presentation import displayed_source_count
from core.safety.disclaimers import DISCLAIMER
from core.state import CaseState
from rules.source_research import WARNING, ResearchRule, illustrate, load_research


def sources(rule: ResearchRule) -> None:
    """Show original citations and access dates."""
    for source in rule.sources:
        st.markdown(f"[{source.section}]({source.url})")
        st.caption(f"Researched {source.retrieved}; {source.access.replace('_', ' ')}.")


def render_rule_facts(case: CaseState) -> None:
    """Show a sourced general rule, not a deadline for the user."""
    if not case.facts_confirmed or not case.facts or not case.jurisdiction:
        return
    if case.deadline_inputs.review_answers.get("court_papers_received") == "yes":
        return
    rule = load_research(case.jurisdiction.state, case.facts.notice_type)
    if rule is None or rule.notice_type != case.facts.notice_type:
        return
    with st.container(border=True):
        st.caption("OFFICIAL-SOURCE GENERAL RULE · LEGAL REVIEW PENDING")
        st.subheader(f"{rule.period_days} {rule.day_count.replace('_', ' ')}")
        st.write(rule.summary)
        st.caption(rule.scope)
        st.caption("This is a general notice period, not a court response date or your deadline.")
        if case.deadline_inputs.printed_period_days not in (None, rule.period_days):
            st.warning("Your notice states a different period. Ask legal help which applies.")
        if case.facts.delivery_method != rule.delivery_method:
            st.warning("Your delivery method is outside this researched scope.")
        with st.expander("Official sources and remaining rule checks"):
            sources(rule)
            for item in rule.pending:
                st.write("• " + item)
        st.caption(DISCLAIMER)


def render_source_demo() -> None:
    """Show only fixed examples, in the offline walkthrough."""
    with st.expander("Official-source counting demonstration (fictional)", expanded=False):
        st.warning(WARNING)
        state = st.selectbox("Research state", ["CA", "NY"], key="source_demo_state")
        rule = load_research(state)
        if rule is None:
            st.info("Source research unavailable.")
            return
        st.write(rule.summary)
        st.caption(rule.scope)
        example = st.selectbox("Fictional example", list(rule.examples), key="source_demo_example")
        result = illustrate(rule, example)
        st.write(f"Fictional personal delivery: {result.fictional_service_date}")
        if result.illustration_date:
            st.metric("Illustrative final counted day", str(result.illustration_date))
            for step in result.calculation_steps:
                st.text(step)
        else:
            st.warning(result.refusal or "No illustration available.")
        st.caption(rule.calendar_scope)
        sources(rule)
        st.caption(DISCLAIMER)


def render_source_count(case: CaseState, *, fictional: bool) -> None:
    """Show the conditional counted day separately from the reviewed deadline."""
    if fictional or not case.deadline or not case.deadline.source_count:
        return
    result = displayed_source_count(case, fictional=fictional)
    with st.container(border=True):
        st.caption("OFFICIAL-SOURCE COUNT · CONDITIONAL INFORMATION")
        if result is None or result.counted_date is None:
            st.write("Standard count unavailable for the confirmed details.")
            for blocker in case.deadline.source_count.blockers:
                st.text(blocker)
            if not case.deadline.source_count.blockers:
                st.write("Source data or confirmed facts changed; start a new review.")
        else:
            st.metric(
                "Conditional counted day — not your confirmed deadline",
                result.counted_date.isoformat(),
            )
            st.warning(
                "This is the standard count if the cited rule and assumptions apply. "
                "Verify this with qualified legal assistance; "
                "do not rely on it as a legal deadline."
            )
            with st.expander(
                "Counting steps, assumptions and original official sources", expanded=True
            ):
                for step in result.calculation_steps:
                    st.text(step)
                st.write("Assumptions and scope")
                for assumption in result.assumptions:
                    st.text(assumption)
                st.caption(
                    f"Calendar coverage through {result.calendar_through}. "
                    "Source retrieval dates are not statutory effective dates."
                )
                for source in result.sources:
                    st.link_button(source.section, source.url)
                    st.caption(f"Retrieved {source.retrieved}; {source.access.replace('_', ' ')}.")
        st.caption(DISCLAIMER)

"""EvictionShield's session-scoped Streamlit workspace."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
from dotenv import load_dotenv
from langgraph.types import Command

from app.export import export_draft
from app.fast_view import clear_fast_preview, fast_review_controls
from app.presentation import (
    DELIVERY_LABELS,
    NOTICE_LABELS,
    aid_first,
    case_alerts,
    confidence_label,
    deadline_display,
    deadline_guidance,
    safe_link,
)
from app.review_integrity import revalidate_review
from app.review_view import collect_review_answers, render_assessment, rule_metadata_blockers
from app.session import decrypt_case, delete_case, save_case
from app.source_rule_view import render_rule_facts, render_source_count, render_source_demo
from app.visuals import (
    HERO,
    agent_board,
    event_trace,
    notice_summary,
    record_event,
    workspace_steps,
)
from app.workspace import (
    ROOT,
    Mode,
    fast_gateway,
    fast_review,
    initial_case,
    live_sample_review,
    manual_case,
    offline_case,
    private_review,
    reopen_case,
    sample_bytes,
    stream_run,
)
from core.agents.aid import aid
from core.agents.court_research import court_reported, court_research_allowed
from core.agents.drafting import MAX_DRAFT_LENGTH, validate_draft_body
from core.documents.deadline_details import calendar_day_gap
from core.graph import build_graph
from core.llm.gateway import from_env
from core.safety.disclaimers import (
    DEADLINE_WARNING,
    DISCLAIMER,
    VERIFIED_DEADLINE_WARNING,
    WELCOME_NOTICE,
)
from core.safety.fast_preview import PreparedFastNotice
from core.state import CaseState, DeadlineInputs, Draft, Jurisdiction, NoticeFacts, RawInput
from knowledge.court_sources import court_sources
from knowledge.notice_assessment import common_questions

MODE_LABELS = {
    "private": "My notice · private",
    "fast": "My notice · fast (Groq)",
    "manual": "Enter or review details · no model",
    "live_sample": "Live fictional sample",
    "offline": "Offline walkthrough",
}
SCENARIOS = {
    "normal": "California · standard notice",
    "ny": "New York · rent demand",
    "urgent": "Urgent · fictional date",
    "low_confidence": "Uncertain extraction",
    "summons": "Court papers · escalate",
    "unknown": "Unknown notice type",
    "unsupported": "Unsupported location",
}
FACT_FIELDS = (
    ("notice_type", "Notice type"),
    ("issue_date", "Issue date (YYYY-MM-DD)"),
    ("service_date", "Date received / served (YYYY-MM-DD)"),
    ("delivery_method", "How was it delivered?"),
    ("amount_claimed", "Amount listed (USD)"),
    ("tenant_name", "Tenant name"),
    ("landlord_name", "Landlord name"),
    ("property_address", "Rental address, including ZIP"),
    ("stated_reason", "Reason stated on notice"),
)


def plain(value: object) -> None:
    """Render data as text, never as untrusted Markdown or HTML."""
    st.text(str(value))


def link(url: str | None, label: str) -> None:
    if safe_link(url):
        assert url is not None
        st.link_button(label, url)


def fictional() -> bool:
    return st.session_state.get("mode") in ("live_sample", "offline")


def current() -> CaseState:
    snapshot = st.session_state.graph.get_state(st.session_state.config)
    return CaseState.model_validate(snapshot.values)


def reset() -> None:
    """Clear session keys, including widgets; do not promise deletion of downloads."""
    if "saved" in st.session_state:
        try:
            delete_case(st.session_state.saved)
        except OSError:
            st.error("Could not delete the saved file. Close other programs using it and retry.")
            return
    st.session_state.clear()
    st.session_state.nonce = uuid4().hex
    st.rerun()


def header(stage: int, case: CaseState | None = None) -> None:
    st.markdown(
        '<div class="es-top"><div class="es-brand"><div class="es-mark" '
        'aria-hidden="true">E</div><div>EvictionShield<span> AI</span></div></div>'
        '<div class="es-header-context">Tenant review workspace</div></div>',
        unsafe_allow_html=True,
    )
    escalated = bool(
        case
        and any(flag in case.flags for flag in ("summons", "unknown", "unsupported", "unconfirmed"))
    )
    st.markdown(
        workspace_steps(stage, escalated=escalated, confirmed=bool(case and case.facts_confirmed)),
        unsafe_allow_html=True,
    )
    st.caption(DISCLAIMER)


def sidebar(pending: tuple[str, ...], started: bool) -> None:
    with st.sidebar:
        st.markdown('<h2 class="es-side-title">Your workspace</h2>', unsafe_allow_html=True)
        if started:
            st.caption(MODE_LABELS[st.session_state.mode])
        else:
            st.caption("Start a review to follow the agents.")
        completed = set(st.session_state.get("completed_nodes", ()))
        st.markdown(
            agent_board(completed, pending, started=started, compact=True), unsafe_allow_html=True
        )
        if pending == ("confirm",):
            st.info("Waiting for you to confirm the notice.")
        elif pending == ("approve",):
            st.info("Waiting for you to review the templates.")
        st.caption("Agent updates show execution, not legal approval.")
        if started:
            with st.expander("Observed workflow events"):
                st.markdown(
                    event_trace(st.session_state.get("activity_events", [])), unsafe_allow_html=True
                )
        st.divider()
        st.markdown("**Privacy**")
        st.caption(
            "Private mode extracts locally. Fast mode sends masked notice content only after "
            "your approval. Public research may use online services. "
            "The session stays in memory unless you save a copy."
        )
        if st.button("Delete session and saved copy", use_container_width=True):
            reset()
        st.caption("Files you downloaded must be deleted separately.")


def run_graph(graph: Any, value: Any, config: dict[str, Any]) -> None:
    """Render completed graph updates and a session-only, allowlisted event trace."""
    completed = set(st.session_state.get("completed_nodes", ()))
    events = list(st.session_state.get("activity_events", []))
    with st.status("Agents working…", expanded=True) as status:
        board = st.empty()
        board.markdown(
            agent_board(completed, (), started=True, running=True), unsafe_allow_html=True
        )

        def report(node: str) -> None:
            nonlocal events
            events = record_event(events, node)
            board.markdown(
                agent_board(completed, (), started=True, running=True), unsafe_allow_html=True
            )

        try:
            stream_run(graph, value, config, completed, report)
            pending = graph.get_state(config).next
        except Exception:
            status.update(label="Workflow stopped", state="error")
            raise
        else:
            board.markdown(agent_board(completed, pending, started=True), unsafe_allow_html=True)
            label = (
                "Ready for fact confirmation"
                if pending == ("confirm",)
                else "Ready for template review"
                if pending == ("approve",)
                else "Workflow complete"
            )
            status.update(label=label, state="complete", expanded=False)
    st.session_state.completed_nodes = sorted(completed)
    st.session_state.activity_events = events


def start_view() -> None:
    st.markdown(HERO, unsafe_allow_html=True)
    st.markdown("### Start a review")
    st.caption(WELCOME_NOTICE)
    with st.expander("Find legal help without uploading a notice"):
        st.caption(
            "If you already have court papers or a date approaching, contact qualified legal "
            "help promptly. Confirm eligibility and current contact details directly."
        )
        for number, resource in enumerate(aid(CaseState(raw_input=RawInput()))["aid"], 1):
            plain(resource.name)
            if resource.description:
                plain(resource.description)
            if resource.phone:
                plain(f"Phone: {resource.phone}")
            link(resource.url, f"Open help directory {number}")
    if not st.checkbox(
        "I understand this is legal information, not legal advice or representation.",
        key="consent",
    ):
        clear_fast_preview()
        st.caption("Confirm the disclaimer to choose a review mode.")
        return
    default = list(MODE_LABELS).index(
        "offline" if os.getenv("DEMO_MODE", "false").lower() == "true" else "private"
    )
    mode: Mode = st.radio(
        "Choose how to begin",
        list(MODE_LABELS),
        index=default,
        format_func=MODE_LABELS.__getitem__,
        horizontal=True,
        key="entry_mode",
    )
    if mode != "fast":
        clear_fast_preview()
    scenario = "normal"
    sample_state = "CA"
    data: bytes | None = None
    suffix = ".txt"
    nonce = st.session_state.nonce
    with st.container(border=True):
        if mode in ("private", "fast"):
            st.subheader("Add your notice")
            st.caption("PDF, photo or plain text · 20 MB max · PDF up to 30 pages")
            if mode == "private":
                st.info(
                    "Your notice is processed by a local Ollama model, not Groq. "
                    "Extraction can take a minute or more. Only the state and notice category "
                    "are used to search public sources."
                )
            else:
                st.info(
                    "Local document reading and masking, followed by opt-in Groq classification "
                    "and local fact extraction. You will review the masked content first."
                )
            method = st.radio(
                "Input format",
                ["Upload a file", "Paste text"],
                horizontal=True,
                key=f"input_{mode}_{nonce}",
            )
            if method == "Upload a file":
                upload = st.file_uploader(
                    "Choose your notice",
                    type=["pdf", "png", "jpg", "jpeg", "txt"],
                    key=f"upload_{mode}_{nonce}",
                )
                if upload is not None:
                    data = upload.getvalue()
                    suffix = Path(upload.name).suffix
                    st.caption(f"{len(data) / 1024:,.1f} KB · processed in memory")
            else:
                text = st.text_area(
                    "Paste the notice here", height=220, key=f"paste_{mode}_{nonce}"
                )
                if text.strip():
                    data = text.encode("utf-8")
        elif mode == "manual":
            st.subheader("Enter details yourself or prefill labeled fields")
            st.caption(
                "No notice text will be sent to a model. Unknown fields stay blank."
                " Public-source research may still retrieve matching official information."
            )
            text = st.text_area("Optional: paste notice text", key=f"manual_{nonce}", height=160)
            data = text.encode("utf-8") if text.strip() else None
            with st.expander("Reopen an encrypted local snapshot"):
                with st.form("reopen_snapshot", clear_on_submit=True):
                    uploaded = st.file_uploader("Encrypted snapshot", type=["eshield"])
                    password = st.text_input("Passphrase", type="password", max_chars=1024)
                    reopen = st.form_submit_button("Reopen for new review")
                if reopen:
                    try:
                        if uploaded is None:
                            raise ValueError("Select a snapshot.")
                        saved = decrypt_case(uploaded.getvalue(), password)
                        start_review(
                            "manual",
                            scenario,
                            sample_state,
                            None,
                            suffix,
                            restored=reopen_case(saved),
                        )
                    except (ValueError, OSError):
                        st.error("Unable to reopen the snapshot. Check the file and passphrase.")
        elif mode == "live_sample":
            st.subheader("See real AI work on a fictional notice")
            st.warning(
                "Only an original, hash-checked bundled sample is used. The configured "
                "model may receive this fictional notice. Do not enter real personal data "
                "during this demonstration. Real rules still require legal review."
            )
            sample_state = st.selectbox(
                "Sample jurisdiction",
                ["CA", "NY"],
                format_func=lambda v: {
                    "CA": "California · pay-or-quit example",
                    "NY": "New York · rent-demand example",
                }[v],
            )
            try:
                preview = sample_bytes(sample_state)
            except (OSError, ValueError):
                st.error("Original sample not available. Restore the bundled eval fixture.")
                return
            st.download_button(
                "Inspect fictional sample (PDF)",
                preview,
                file_name="FICTIONAL-notice.pdf",
                mime="application/pdf",
            )
            st.caption(
                "Actual inference and configured public-source retrieval; needs working providers."
            )
        else:
            st.subheader("Rehearse without an API or model")
            st.warning(
                "Fictional replay. Dates are fixed test fixtures, not law. No live "
                "legal research or model calls are made in this walkthrough."
            )
            scenario = st.selectbox(
                "Choose a scenario",
                list(SCENARIOS),
                format_func=SCENARIOS.__getitem__,
            )
            render_source_demo()

        if mode == "fast":
            fast_review_controls(
                data,
                suffix,
                on_approve=lambda prepared, fingerprint: start_review(
                    "fast",
                    scenario,
                    sample_state,
                    None,
                    suffix,
                    prepared=prepared,
                    approved_fingerprint=fingerprint,
                ),
            )
        else:
            enabled = mode != "private" or data is not None
            if st.button(
                "Start review", type="primary", disabled=not enabled, use_container_width=True
            ):
                start_review(mode, scenario, sample_state, data, suffix)


def start_review(
    mode: Mode,
    scenario: str,
    sample_state: str,
    data: bytes | None,
    suffix: str,
    *,
    prepared: PreparedFastNotice | None = None,
    approved_fingerprint: str | None = None,
    restored: CaseState | None = None,
) -> None:
    try:
        gateway = None
        retriever = None
        messages: list[str] = []
        with st.status("Preparing your review…", expanded=True) as status:
            if mode == "offline":
                initial = offline_case(scenario)
                st.write("Loaded fictional replay; no provider called.")
            else:
                if mode == "manual":
                    initial = restored or manual_case(data, suffix)
                    st.write("Prepared literal fields for manual confirmation; no model called.")
                else:
                    gateway = fast_gateway() if mode == "fast" else from_env()
                if mode == "fast":
                    if prepared is None or approved_fingerprint is None:
                        raise ValueError("Masked preview approval required")
                    st.write("Sending the approved masked notice to Groq…")
                    outcome = fast_review(
                        prepared, gateway, approved_fingerprint=approved_fingerprint
                    )
                    st.write("Restoring and validating facts locally…")
                elif mode == "private":
                    if data is None:
                        raise ValueError("No input")
                    st.write("Reading file and extracting facts locally…")
                    outcome = private_review(data, suffix, gateway)
                elif mode == "live_sample":
                    st.write("Checking bundled sample and running configured model…")
                    outcome = live_sample_review(sample_state, gateway)
                if mode != "manual":
                    st.write("Resolving location from the local ZIP table…")
                    initial = initial_case(outcome.facts, deadline_inputs=outcome.deadline_inputs)
                st.write("Loading available local knowledge and configured fallback…")
                from knowledge.index_store import load_local_retriever
                from knowledge.web.tavily import from_env as web_retriever

                local, messages = load_local_retriever(ROOT / "knowledge" / "index")
                retriever = web_retriever(local)
            status.update(label="Input prepared", state="complete", expanded=False)
        graph = build_graph(demo=mode == "offline", gateway=gateway, retriever=retriever)
        config = {"configurable": {"thread_id": uuid4().hex}}
        run_graph(graph, initial.model_dump(), config)
        st.session_state.update(graph=graph, config=config, mode=mode, index_messages=messages)
        st.rerun()
    except Exception:
        st.session_state.pop("completed_nodes", None)
        st.session_state.pop("activity_events", None)
        if mode == "fast":
            st.error(
                "Fast review could not finish. An attempted request may already have sent "
                "the approved masked content. No case results are shown. "
                "Prepare and approve a fresh preview, or choose private or no-model review."
            )
        else:
            st.error(
                "Could not start the review. Check provider configuration, local Ollama "
                "for private notices, OCR setup and file format. No results are shown. "
                "Choose Enter or review details · no model to continue without inference."
            )


def confirm_view(case: CaseState) -> None:
    assert case.facts is not None and case.jurisdiction is not None
    st.title("Check your notice details")
    st.caption("FACT CONFIRMATION")
    st.write(
        "Correct any missing or incorrect fields. The original confidence is not proof of accuracy."
    )
    if case.facts.notice_type == "petition_summons":
        if fictional():
            st.warning("Fictional court-paper scenario. A real case needs immediate legal help.")
        else:
            st.error(
                "This document appears to contain court papers. If so, contact qualified legal "
                "assistance immediately. You can still check the extracted details here."
            )
    if (
        any(
            case.facts.confidence.get(k, 0) < 0.8
            for k in ("notice_type", "service_date", "delivery_method")
        )
        or case.jurisdiction.confidence < 0.8
    ):
        st.warning("Some important details need your attention. Leave unknown values blank.")
    facts = case.facts.model_dump(mode="json")
    loc = case.jurisdiction.model_dump()
    with st.form("fact_review"):
        st.subheader("Notice information")
        for index in range(0, len(FACT_FIELDS), 2):
            columns = st.columns(2)
            for col, (field, label) in zip(columns, FACT_FIELDS[index : index + 2]):
                with col:
                    if field in ("notice_type", "delivery_method"):
                        options = NOTICE_LABELS if field == "notice_type" else DELIVERY_LABELS
                        facts[field] = st.selectbox(
                            label,
                            list(options),
                            index=list(options).index(facts[field]),
                            format_func=options.__getitem__,
                        )
                    else:
                        value = facts[field]
                        facts[field] = (
                            st.text_input(
                                label,
                                value="" if value is None else str(value),
                            ).strip()
                            or None
                        )
                    st.caption(
                        "Extracted confidence: "
                        + confidence_label(facts["confidence"].get(field, 0))
                    )
        st.divider()
        st.subheader("Rental location")
        st.caption("Local rules can depend on the city and county. Check both.")
        cols = st.columns([1, 2, 2])
        for col, field in zip(cols, ("state", "county", "city"), strict=True):
            loc[field] = col.text_input(field.title(), value=loc[field] or "").strip() or None
        st.caption(f"Location confidence: {confidence_label(loc['confidence'])}")
        inputs: dict[str, object] = {}
        if st.session_state.mode != "offline":
            with st.expander("Deadline details — check against your notice", expanded=True):
                extracted = case.deadline_inputs
                st.caption(
                    "Dates and day counts below are copied from the notice, not verified law. "
                    "Correct them against the original document."
                )
                inputs["printed_period_days"] = (
                    st.text_input(
                        "Number of days written on the notice",
                        value=""
                        if extracted.printed_period_days is None
                        else str(extracted.printed_period_days),
                        placeholder="Leave blank if not explicitly stated",
                    ).strip()
                    or None
                )
                if extracted.printed_period_days is None:
                    st.caption(
                        "No unambiguous written day count found. Do not fill with a date gap."
                    )
                units = (None, "calendar_days", "court_days", "business_days")
                unit_labels = {
                    None: "Not specified",
                    "calendar_days": "Calendar days",
                    "court_days": "Court days",
                    "business_days": "Business days",
                }
                unit = st.selectbox(
                    "Day-count unit written on the notice",
                    units,
                    index=units.index(extracted.printed_period_unit),
                    format_func=unit_labels.__getitem__,
                )
                inputs["printed_period_unit"] = unit if inputs["printed_period_days"] else None
                inputs["printed_deadline"] = (
                    st.text_input(
                        "Date printed as deadline (YYYY-MM-DD)",
                        value=""
                        if extracted.printed_deadline is None
                        else extracted.printed_deadline.isoformat(),
                    ).strip()
                    or None
                )
                if extracted.printed_deadline is None:
                    st.caption("No unambiguous printed deadline found. Add it only if stated.")
                document_gap(case, provisional=True)
                if st.session_state.mode in ("private", "fast", "manual"):
                    inputs["applicability_confirmed"] = st.checkbox(
                        "Qualified legal help confirmed the reviewed rule applies to this notice, "
                        "including local rules and special housing protections.",
                        disabled=bool(rule_metadata_blockers(case)),
                    )
                    st.caption(
                        "Leave unchecked if unsure. "
                        "A separate source-backed count may be available."
                    )
            answers = collect_review_answers(case)
            if (
                (loc["state"] or "").upper() != case.jurisdiction.state
                or facts["notice_type"] != case.facts.notice_type
                or any(
                    str(loc.get(field) or "").strip().casefold()
                    != str(getattr(case.jurisdiction, field) or "").strip().casefold()
                    for field in ("county", "city")
                )
            ):
                # The form can change jurisdiction/type at submission. Never carry
                # state-specific answers or approval into the changed scope.
                shared = {question.id for question in common_questions()}
                answers = {key: value for key, value in answers.items() if key in shared}
                inputs["applicability_confirmed"] = False
            inputs["review_answers"] = answers
        checked = st.checkbox(
            "I checked the details against the notice and confirmed the location."
        )
        left, right = st.columns(2)
        proceed = left.form_submit_button(
            "Confirm and continue", type="primary", use_container_width=True
        )
        referral = right.form_submit_button(
            "I'm unsure — find legal help", use_container_width=True
        )
    if referral:
        # Court papers are important even if the other facts were not confirmed.
        reported_answers = inputs.get("review_answers")
        if (
            isinstance(reported_answers, dict)
            and reported_answers.get("court_papers_received") == "yes"
        ):
            resume({"confirmed": False, "court_papers_reported": True})
        else:
            resume({"confirmed": False})
    elif proceed:
        if not checked:
            st.warning("Confirm the details first, or choose the legal help option.")
            return
        try:
            # Human confirmation is distinct from model confidence.
            if st.session_state.mode != "offline":
                for field in ("notice_type", "service_date", "delivery_method"):
                    if facts[field] not in (None, "", "unknown"):
                        facts["confidence"][field] = 1.0
                if all(loc.get(field) for field in ("state", "county", "city")):
                    loc["confidence"] = 1.0
                    loc["local_rules_flags"] = [
                        f for f in loc["local_rules_flags"] if f != "CONFIRM_LOCATION"
                    ]
                else:
                    loc["confidence"] = 0.0
                    loc["local_rules_flags"] = list(
                        set(loc["local_rules_flags"]) | {"CONFIRM_LOCATION"}
                    )
            loc["state"] = (loc["state"] or "ZZ").upper()
            payload = {
                "confirmed": True,
                "facts": NoticeFacts.model_validate(facts).model_dump(mode="json"),
                "jurisdiction": Jurisdiction.model_validate(loc).model_dump(mode="json"),
                "deadline_inputs": DeadlineInputs.model_validate(inputs).model_dump(mode="json"),
            }
        except ValueError:
            st.error(
                "Check the date format, numeric amount, notice days and two-letter state code."
            )
            return
        resume(payload)


def resume(answer: Any) -> None:
    try:
        run_graph(st.session_state.graph, Command(resume=answer), st.session_state.config)
        st.rerun()
    except Exception:
        # The checkpoint may have advanced partway. Never render partial results as complete.
        st.session_state.workflow_failed = True
        st.rerun()


def aid_cards(case: CaseState) -> None:
    st.subheader("Find legal help")
    st.caption(
        "Contact providers directly to confirm eligibility, availability "
        "and current contact details. "
        "A listing does not guarantee representation. We do not send your notice to providers."
    )
    categories = {
        "legal_aid": "Legal aid intake",
        "tenant_hotline": "Tenant help line",
        "referral_directory": "Find a provider",
        "court_self_help": "Court information (not representation)",
    }
    if not case.aid:
        st.info(
            "No matching directory entry is available. Seek qualified local legal help promptly."
        )

    def render_resource(number: int, *, compact: bool = True) -> None:
        resource = case.aid[number - 1]
        with st.container(border=True):
            if resource.synthetic:
                st.warning("Fictional example — not a real referral")
            if resource.kind:
                st.caption(categories.get(resource.kind, resource.kind))
            plain(resource.name)
            if resource.coverage:
                plain(resource.coverage)
            if resource.phone:
                plain(f"Phone: {resource.phone}")
            link(resource.url, f"Open resource {number}")
            details = (
                st.expander(f"Eligibility, contact details & sources {number}")
                if compact
                else st.container()
            )
            with details:
                if resource.description:
                    plain(resource.description)
                if resource.contact_instructions:
                    plain(resource.contact_instructions)
                if resource.eligibility:
                    plain(resource.eligibility)
                if resource.source_checked_on:
                    st.caption(f"Public sources checked: {resource.source_checked_on}")
                for index, url in enumerate(resource.source_urls, 1):
                    if url != resource.url:
                        link(url, f"Source {number}.{index}")

    if case.aid:
        cols = st.columns(min(2, len(case.aid)))
        for number, col in enumerate(cols, 1):
            with col:
                render_resource(number)
        if len(case.aid) > 2:
            with st.expander(f"More legal help ({len(case.aid) - 2} resources)"):
                for number in range(3, len(case.aid) + 1):
                    render_resource(number, compact=False)


def document_gap(case: CaseState, *, provisional: bool = False) -> None:
    """Show ordinary date arithmetic, separately from any legal deadline."""
    service = case.facts.service_date if case.facts else None
    printed = case.deadline_inputs.printed_deadline
    days = calendar_day_gap(service, printed)
    if days is not None:
        label = "Provisional calendar-day interval" if provisional else "Calendar-day interval"
        st.markdown(f"**{label}: {days} days**")
        plain(f"{service} to {printed} (printed requested date minus service date).")
        if provisional:
            st.caption("Based on extracted dates; recalculated after you confirm your edits.")
        st.caption(
            "Date difference only — not the number of days written on the notice, "
            "a statutory notice period, or a verified deadline. Verify with qualified legal help."
        )
    elif service is not None and printed is not None:
        st.warning(
            "The printed requested date is before service. Check both dates with legal help."
        )
    else:
        st.caption("Calendar-day interval unavailable until both dates are known.")


def notice_timing_panel(case: CaseState) -> None:
    """Retain confirmed notice timing without implying legal review."""
    inputs = case.deadline_inputs
    with st.container(border=True, key="printed_date_card"):
        st.caption("REQUESTED DATE PRINTED ON YOUR NOTICE — NOT A VERIFIED DEADLINE")
        st.subheader(
            inputs.printed_deadline.strftime("%b %d, %Y")
            if inputs.printed_deadline
            else "Printed requested date not provided"
        )
        if inputs.printed_period_days is None:
            plain("Written notice period: Not provided")
        else:
            unit = (inputs.printed_period_unit or "days (counting method not specified)").replace(
                "_", " "
            )
            plain(f"Written notice period: {inputs.printed_period_days} {unit}")
        document_gap(case)
        if (
            case.facts_confirmed
            and not court_reported(case)
            and case.facts
            and inputs.printed_period_unit == "calendar_days"
            and inputs.printed_period_days is not None
        ):
            elapsed = calendar_day_gap(case.facts.service_date, inputs.printed_deadline)
            if elapsed is not None:
                if elapsed == inputs.printed_period_days:
                    st.success(
                        "The written calendar-day count matches the difference between "
                        "the confirmed dates. This is document arithmetic only."
                    )
                else:
                    st.warning(
                        f"The notice states {inputs.printed_period_days} calendar days, "
                        f"but the dates are {elapsed} days apart. Review the discrepancy "
                        "with qualified legal help; this is not a legal determination."
                    )
        if court_reported(case):
            st.caption(
                "This date belongs to the uploaded notice; it is not a confirmed "
                "court response or hearing date."
            )
        st.caption(DISCLAIMER)


def deadline_panel(case: CaseState) -> None:
    display = deadline_display(case.deadline, fictional=fictional())
    card_key = (
        "deadline_reviewed"
        if display.reviewed
        else "deadline_example"
        if display.value is not None
        else "deadline_pending"
    )
    with st.container(border=True, key=card_key):
        guidance = deadline_guidance(case, fictional=fictional())
        st.caption("DEADLINE STATUS")
        st.subheader(guidance.title)
        st.caption(guidance.detail)
        d = case.deadline
        if display.reviewed:
            st.caption(d.verify_warning if d and d.verify_warning else VERIFIED_DEADLINE_WARNING)
        elif display.value is not None:
            st.caption(
                d.verify_warning
                if d and d.verify_warning
                else "Fictional date only; verify with qualified legal assistance."
            )
        else:
            # A missing or withheld date is explained calmly, with a visible verify warning.
            st.caption(DEADLINE_WARNING)
        st.caption(DISCLAIMER)
        if d:
            with st.expander("Calculation, assumptions and rule sources", expanded=False):
                for step in d.calculation_steps:
                    # Withhold dates via calculation steps when the result failed the display gate.
                    if d.response_deadline is not None and display.value is None:
                        st.caption(
                            "Calculation details withheld until review metadata is complete."
                        )
                        break
                    plain(step)
                if display.value is not None or d.response_deadline is None:
                    plain("Assumptions: " + ("; ".join(d.assumptions) or "None recorded"))
                plain(f"Rule: {d.rule_id} · Effective date: {d.rule_effective_date or 'Unknown'}")
                if display.reviewed:
                    plain(
                        f"Review recorded: {d.reviewed_by}, {d.reviewed_on}; "
                        f"through {d.reviewed_through}"
                    )
                    plain(f"Rule section: {d.source_section}; retrieved {d.source_retrieved_date}")
                    plain(
                        f"Calendar: {d.calendar_source_section}; "
                        f"retrieved {d.calendar_retrieved_date}"
                    )
                    link(d.calendar_source_url, "Calendar source")
                link(d.source_url, "Rule source")

    render_source_count(case, fictional=fictional())
    if st.session_state.mode != "offline" and case.facts_confirmed:
        notice_timing_panel(case)
    if st.session_state.mode != "offline" and not display.reviewed:
        render_rule_facts(case)
    if not fictional() and case.facts_confirmed:
        render_assessment(case)


def facts_panel(case: CaseState) -> None:
    with st.expander("Notice and confirmed location", expanded=False):
        st.caption("Confirmed by you" if case.facts_confirmed else "Not confirmed")
        if case.facts:
            for field, label in FACT_FIELDS:
                value = getattr(case.facts, field)
                if field == "notice_type":
                    value = NOTICE_LABELS.get(str(value), value)
                if field == "delivery_method":
                    value = DELIVERY_LABELS.get(str(value), value)
                st.caption(label)
                plain(value if value is not None else "Not provided")
        if case.jurisdiction:
            plain(
                ", ".join(
                    filter(
                        None,
                        [
                            case.jurisdiction.city,
                            case.jurisdiction.county,
                            case.jurisdiction.state,
                        ],
                    )
                )
            )
            if case.jurisdiction.local_rules_flags:
                st.warning("Local rules or location may need further verification.")


def research_panel(case: CaseState) -> None:
    court = court_reported(case)
    st.subheader("Court-process information" if court else "Rights and source information")
    if court:
        st.caption(
            "General information about court papers, not a calculated court deadline "
            "or filing instruction."
        )
    for message in st.session_state.get("index_messages", []):
        prefix, separator, _ = message.partition(":")
        if separator and len(prefix) == 2 and prefix.isupper():
            if not case.jurisdiction or prefix != case.jurisdiction.state:
                continue
        plain(message)
    if court and court_research_allowed(case) and st.session_state.mode != "offline":
        assert case.jurisdiction is not None
        loc = case.jurisdiction
        sources = court_sources(loc.state, county=loc.county, city=loc.city)
        if sources:
            st.markdown("**Official court-information links**")
            st.caption("Navigation links only; retrieved evidence is listed separately below.")
            for source in sources:
                link(str(source.url), source.title or "Official source")
    if st.session_state.mode == "offline":
        st.info(
            "Offline replay does not retrieve legal evidence. "
            "Use the live fictional sample to see cited research."
        )
    if not case.rights:
        st.info("No research result available for this case.")
        return
    citations = case.rights.citations
    if citations:
        if any(c.authority_level == "live_unverified" for c in citations):
            st.warning("Live web evidence is unverified. It may not apply to your situation.")
        else:
            st.warning("Curated official sources · legal review pending.")
    # Keep the complete backend text, including warnings, reference numbers and questions.
    with st.container(border=True):
        st.caption("Research summary")
        plain(case.rights.summary)
    if citations:
        st.markdown("**Source references**")
        for number, citation in enumerate(citations, 1):
            with st.container(border=True):
                source_status = (
                    "Live / unverified"
                    if citation.authority_level == "live_unverified"
                    else "Legal review pending"
                )
                st.caption(f"Source {number} · {source_status}")
                plain(citation.section or "Section not recorded")
                st.caption(f"Effective or retrieved: {citation.effective_or_retrieved_date}")
                link(citation.source_url, f"Open cited source {number}")
    if case.rights.removed_claims:
        st.caption(f"Rejected unsupported selections: {case.rights.removed_claims}")


def checklist(case: CaseState) -> None:
    st.subheader("Your next steps")
    steps = case.action_plan.steps if case.action_plan else []
    if not steps:
        st.info("No checklist available. Ask legal help about your next step.")
        return
    checked = 0
    display = deadline_display(case.deadline, fictional=fictional())
    for i, step in enumerate(steps):
        if case.deadline and case.deadline.response_deadline is not None and display.value is None:
            if str(case.deadline.response_deadline) in step:
                step = "Ask qualified legal help to confirm the deadline."
        checked += int(st.checkbox(step, key=f"action_{i}"))
    st.progress(checked / len(steps), text=f"{checked} of {len(steps)} items checked")
    st.caption("Checking an item does not extend a deadline or confirm legal compliance.")


def export_view(draft: Draft) -> Draft:
    """Carry the fictional warning into downloaded samples (not just the screen)."""
    if not fictional():
        return draft
    return draft.model_copy(
        update={
            "title": "FICTIONAL SAMPLE — " + draft.title,
            "verify_warning": draft.verify_warning + " Fictional sample only. Do not send or file.",
        }
    )


def draft_panel(case: CaseState, pending: tuple[str, ...]) -> None:
    st.subheader("Preparation templates")
    if court_reported(case):
        st.info(
            "Court-paper route: use the evidence checklist and legal help contacts. "
            "No court-response draft or filing is generated."
        )
        return
    st.info(
        "Optional editable letters, evidence lists and questions; not a court response. "
        "Ask legal help before sending anything. Keep private checklists private."
    )
    if pending == ("approve",):
        edits: list[Draft] = []
        with st.form("draft_review"):
            for i, draft in enumerate(case.drafts):
                st.warning(draft.review_banner)
                st.caption(draft.disclaimer + " " + draft.verify_warning)
                edits.append(
                    draft.model_copy(
                        update={
                            "body": st.text_area(
                                draft.title,
                                draft.body,
                                key=f"draft_{i}",
                                height=220,
                                max_chars=MAX_DRAFT_LENGTH,
                            )
                        }
                    )
                )
            checked = st.checkbox(
                "I reviewed every edited template and understand it is not a court filing."
            )
            cols = st.columns(2)
            approved = cols[0].form_submit_button("Approve and unlock downloads", type="primary")
            skipped = cols[1].form_submit_button("Skip templates")
        if skipped:
            resume(False)
        elif approved:
            if not checked:
                st.warning("Review and check the confirmation before unlocking downloads.")
                return
            try:
                for draft in edits:
                    validate_draft_body(draft.body)
            except ValueError:
                st.error("Check that every draft is nonempty and contains supported text.")
                return
            resume({"approved": True, "drafts": [draft.model_dump() for draft in edits]})
    else:
        approved_drafts = [d for d in case.drafts if d.approved]
        if not approved_drafts:
            st.info("No approved templates to download.")
        for i, draft in enumerate(approved_drafts):
            with st.container(border=True):
                st.markdown(f"**{draft.title}**")
                st.warning(draft.review_banner)
                st.caption(draft.disclaimer + " " + draft.verify_warning)
                plain(draft.body)
                cols = st.columns(2)
                for col, (fmt, mime) in zip(
                    cols,
                    (
                        (
                            "docx",
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        ),
                        ("pdf", "application/pdf"),
                    ),
                    strict=True,
                ):
                    try:
                        content = export_draft(export_view(draft), fmt)
                    except Exception:
                        col.error(f"{fmt.upper()} export unavailable.")
                    else:
                        prefix = "FICTIONAL-" if fictional() else ""
                        col.download_button(
                            f"Download {fmt.upper()}",
                            content,
                            file_name=f"{prefix}template-{i + 1}.{fmt}",
                            mime=mime,
                            key=f"export_{i}_{fmt}",
                        )


def results_view(case: CaseState, pending: tuple[str, ...]) -> None:
    original = case
    case = revalidate_review(case, fictional=fictional())
    review_withheld = bool(
        original.deadline
        and original.deadline.response_deadline
        and case.deadline
        and not case.deadline.response_deadline
    )
    st.title("Your notice review")
    if review_withheld:
        st.warning("The previously recorded review could not be revalidated. Start a new review.")
    for alert in case_alerts(case, fictional=fictional()):
        if alert.level == "error":
            st.error(alert.message)
        else:
            st.warning(alert.message)
    priority = aid_first(case, fictional=fictional())
    # Place legal help before other outputs on all escalation/uncertainty branches.
    if priority:
        aid_cards(case)
    location = (
        case.jurisdiction.state
        if case.jurisdiction and case.jurisdiction.state != "ZZ"
        else "Unknown"
    )
    guidance = deadline_guidance(case, fictional=fictional())
    cols = st.columns(3)
    cols[0].metric("Confirmed state" if case.facts_confirmed else "Reported state", location)
    cols[1].metric("Source references", len(case.rights.citations) if case.rights else 0)
    cols[2].metric("Deadline status", guidance.metric)
    st.markdown(notice_summary(case), unsafe_allow_html=True)
    deadline_panel(case)
    facts_panel(case)
    if pending == ("approve",):
        st.info(
            "Open Review & export when ready. "
            "Downloads remain locked until you review every template."
        )
    # Tabs keep the result workspace manageable; escalation stays visible above them.
    tabs = st.tabs(
        ["Action checklist", "Rights & sources", "Review & export"]
        + ([] if priority else ["Legal help"])
        + ["Agent activity"]
    )
    with tabs[0]:
        checklist(case)
    with tabs[1]:
        research_panel(case)
    with tabs[2]:
        if review_withheld:
            st.info("Templates withheld until a new notice review is completed.")
        else:
            draft_panel(case, pending)
    if not priority:
        with tabs[3]:
            aid_cards(case)
    with tabs[-1]:
        st.subheader("Agent workflow")
        st.caption(
            "Observed graph updates only. A stage reporting an update is not legal approval."
        )
        st.markdown(
            agent_board(set(st.session_state.get("completed_nodes", ())), pending, started=True),
            unsafe_allow_html=True,
        )
        st.markdown("**Observed event order**")
        st.markdown(
            event_trace(st.session_state.get("activity_events", [])),
            unsafe_allow_html=True,
        )
    if not pending and not fictional():
        with st.expander("Optional local storage"):
            st.caption(
                "Encrypted snapshot stored locally; the passphrase is required to reopen it. "
                "Use a strong unique passphrase. It is not recoverable."
            )
            with st.form("save_encrypted_snapshot", clear_on_submit=True):
                opted_in = st.checkbox("I choose to save this case locally.")
                passphrase = st.text_input("Snapshot passphrase", type="password", max_chars=1024)
                save = st.form_submit_button("Save encrypted case")
            if save:
                if not opted_in:
                    st.error("Select the explicit storage consent before saving.")
                else:
                    try:
                        path = save_case(case, ROOT / "private_sessions", passphrase)
                        if "saved" in st.session_state:
                            try:
                                delete_case(st.session_state.saved)
                            except OSError:
                                delete_case(path)
                                raise
                        st.session_state.saved = path
                    except (OSError, ValueError):
                        st.error("Unable to save. Enter a passphrase of at least 12 characters.")
                    else:
                        st.success("Encrypted snapshot saved locally.")
                        st.caption(path.name)
            if "saved" in st.session_state:
                st.caption("Use Delete session and saved copy to remove the saved file.")
    if not pending:
        if court_reported(case):
            st.success(
                "Court-paper review ready. Use your preparation checklist, source links "
                "and legal help contacts; the court response date needs separate review."
            )
        elif any(flag in case.flags for flag in ("unknown", "unsupported", "unconfirmed")):
            st.info(
                "Notice review paused. Your available details and legal help contacts are ready."
            )
        else:
            st.success("Notice review complete. Your available sources and next steps are ready.")


def main() -> None:
    load_dotenv(ROOT / ".env")
    st.set_page_config(page_title="EvictionShield AI", page_icon="◈", layout="wide")
    st.markdown(
        "<style>" + (ROOT / "app" / "styles.css").read_text(encoding="utf-8") + "</style>",
        unsafe_allow_html=True,
    )
    if "nonce" not in st.session_state:
        st.session_state.nonce = uuid4().hex
    started = "graph" in st.session_state
    pending = (
        tuple(st.session_state.graph.get_state(st.session_state.config).next) if started else ()
    )
    sidebar(pending, started)
    failed = bool(st.session_state.get("workflow_failed"))
    stage = 0 if not started else 1 if pending == ("confirm",) else 2 if pending or failed else 3
    case = current() if started and not failed else None
    header(stage, case)
    if not started:
        start_view()
        return
    if st.session_state.get("workflow_failed"):
        st.error(
            "The workflow stopped unexpectedly. Delete this session and try again; "
            "partial results are hidden."
        )
        return
    if st.session_state.mode == "fast":
        st.info(
            "Fast mode: masked content was submitted with approval. Facts were restored locally."
        )
    if fictional():
        st.warning(
            "FICTIONAL DEMONSTRATION — not a real eviction case. "
            + (
                "Fixed synthetic replay; no live research."
                if st.session_state.mode == "offline"
                else "Actual inference on a bundled sample; no legal approval."
            )
        )
    assert case is not None
    if pending == ("confirm",):
        confirm_view(case)
    else:
        results_view(case, pending)


if __name__ == "__main__":
    main()

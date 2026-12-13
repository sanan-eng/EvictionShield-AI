# Phase 13.1 — Professional tenant review workspace

Apply on top of Phase 12.6. This is a presentation-only refresh, with one
session-local addition: a bounded event trace of allowlisted graph node names.
No new dependencies, network calls, LLM prompts, legal rules, credentials or
persistence. All original widget labels and backend flow gates remain intact.

## Interface

- Cohesive deep teal/ink, sage, off-white surfaces, editorial welcome heading,
  mobile layout, native accessible inputs, keyboard focus and reduced-motion CSS.
- A four-stage workspace stepper: escalation paths show the legal review stage
  was not run, and rejected facts are not presented as confirmed.
- Six agent-stage cards in the sidebar and a full Agent Activity tab in results.
  The live board updates only when LangGraph emits a node update. Waiting and
  not-run states are distinct. The count is stages that reported updates, not a
  percent completion, successful legal verification, or evidence of an LLM call.
  Offline replay is still marked fictional and makes no inference calls.
- Timeline of the observed graph update order: known nodes only, maximum 40
  events. Confirmation and draft-review submissions do not imply approval.
  Deleting the session clears the trace; no raw notice content is recorded in it.
- Results summary: notice type, received date, claimed amount, and rental location.
  User content in HTML is escaped; missing values remain visibly missing.
- Separate legal deadline status, printed date and source checks. Unreviewed
  dates remain withheld; the priority legal aid and conditional warning system
  are unchanged.
- Rights and sources, action checklist, editable templates, legal aid contacts,
  and agent activity remain accessible in the native result tabs. Export still
  requires the explicit human approval gate.

## Install and test

Stop Streamlit, back up any custom changes, then extract the zip into your
existing project root. Ensure the archive's hidden `.streamlit/config.toml`
is also replaced; restart Streamlit for the theme to apply.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_phase13_1_visual_workspace.py -v
.\.venv\Scripts\python.exe -m pytest tests/test_phase12_ui.py tests/test_phase12_6_context_warnings.py -q
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_e2e
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

The archive also includes the previous confirmed 30-second AppTest cold-start
timeout correction for Windows.

## Hackathon rehearsal

1. Open the welcome screen and show that the six stages are not started.
2. Accept the disclaimer and select Offline walkthrough / California standard notice.
3. Start review. Confirm that the Document and Jurisdiction stages have reported
   updates and the human confirmation gate is waiting.
4. Confirm the fictional facts. Open Agent Activity: show the observed node
   order, source and planning stages, and the next gate for templates. Explain
   the distinction between replay and real inference.
5. Approve reviewed fictional templates and demonstrate PDF/DOCX downloads; or
   skip templates to show downloads remain locked.
6. Delete the session and run the court-paper scenario: show only the stages
   that reported updates, specific escalation and legal aid first. No pre-court
   deadline or drafting for court papers.
7. If credentials and corpus are configured, choose Live fictional sample:
   real inference/retrieval on a bundled fictional notice, not tenant data.
   Pending real rules continue to withhold an individual legal deadline.

## Manual visual verification

In Chrome, check 1440×900 desktop, 768px tablet and 390px phone widths
(DevTools > responsive device toolbar). Verify the hero and native controls,
sidebar open/close, agent cards and tabs, long notice fields, focus outlines
and no horizontal page scrolling. The CSS includes responsive rules and no
remote assets.

Automated UI interactions passed via Streamlit AppTest, including the full
existing legal/approval gates. The scratch Chromium binary was unavailable,
so real-browser screenshot and visual/mobile inspection could not be completed
here. Complete that manual visual check locally before recording the demo.
No real-world accuracy or latency is claimed by the workflow activity panel.

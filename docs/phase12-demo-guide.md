# Phase 12 — presentation and judging rehearsal

## Install the patch

Back up the existing Windows project. Close Streamlit (Ctrl+C). Extract the patch
into the project root, replacing the matching application and theme files, keeping
the folders intact. There are no new Python dependencies. Do not overwrite your
.env, corpus indexes, reviewed data, or previous local fixes.

From the project root in the PyCharm terminal:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_phase12_ui.py -q
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_e2e
.\.venv\Scripts\python.exe -m scripts.llm_smoke_test
.\.venv\Scripts\python.exe -m scripts.hackathon_check --require-corpus
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

Unix alternative: use `.venv/bin/python` in place of the Windows interpreter.
Open the local URL printed by Streamlit (normally http://localhost:8501).
Keep your working provider configuration, Tavily settings, and OCR paths.
The app uses the pinned Streamlit 1.41.1 and LangGraph 0.2.67.
If the prerequisite audit warns that rules are pending, that is expected; the
app must not calculate a production date until the required review exists.

## Modes

| Mode | Input | What actually runs |
|---|---|---|
| My notice | PDF, photo, TXT, pasted text | Local-only extraction; real graph, configured research, deadline safeguards, directory and templates |
| Live fictional sample | Original fixed CA or NY fixture | Actual model inference on a SHA-256 checked synthetic PDF; normal graph and source retrieval; real deadline rules remain blocked |
| Offline walkthrough | Fixed replay/scenario | No model or live research; synthetic planner fixture, human gates, local directory, templates and exports |

The live sample mode cannot accept an arbitrary uploaded file. Only the two bundled,
unchanged PDFs from Phase 11.1 are eligible for synthetic hosted extraction. Do not
enter personal information in demo modes. If a sample hash fails, restore the
original fixture. Do not regenerate a hash to approve an arbitrary file.

Live research uses the project's existing curated-first, allowlisted fallback
path. The offline mode explicitly does not make legal claims or fabricate citations.
All sample exports are prominently marked fictional. The offline urgent date is
a fixed example, never a calculated CA or NY deadline.

## Two-minute pitch and rehearsal

Before the event: use the live sample once, confirm automatic extraction, check
that local indexes are available and that both Groq and Ollama smoke tests pass.
Keep the offline mode ready in case the internet or API becomes unavailable.

**0:00–0:15 — problem.** “An eviction notice can be overwhelming. EvictionShield
helps people understand the document, find the right sources, and prepare for
qualified legal assistance. It does not replace a lawyer.”

**0:15–0:35 — input and privacy.** Choose Live fictional sample (California).
Inspect the clearly fictional PDF, accept the legal-information disclaimer and
start review. Explain that only bundled synthetic notices are eligible for hosted
demo extraction; actual tenant notices use local Ollama.

**0:35–0:55 — agent coordination.** Point out the six agent tasks and the
fact-confirmation interrupt. Review the notice type, service date, amounts and
jurisdiction. Confirm them. Show the actual graph progress.

**0:55–1:20 — trust.** Show the real deadline assessment: “Not established”
is the correct result when legal review is pending. No LLM invents dates.
Open Rights & sources, show original links and retrieved dates; distinguish curated
legal-review-pending passages from live-unverified search. Point out legal aid first.
Never imply citation presence proves legal applicability.

**1:20–1:40 — action.** Show the interactive checklist. In Review & export,
edit a fictional template, approve it, then show the DOCX/PDF downloads.
Explain that nothing is filed or sent automatically.

**1:40–2:00 — evidence and impact.** Summarize your Phase 11.1 benchmark: on ten
synthetic notices (90 evaluated fields) Groq achieved 90/90 raw and grounded,
Ollama 85/90 raw and 90/90 grounded, and mean extraction times were 2.55s and
53.47s respectively. These are the developer's recorded laptop benchmark, not
a claim of production legal accuracy or new Phase 12 model performance.
The graph uses data-driven state modules to extend coverage after review.
Close with privacy and qualified legal review.

If the internet fails: use Offline walkthrough > Urgent. Clearly identify the
fictional date, show priority legal-help navigation and approval/exports.
The offline walkthrough does not demonstrate actual inference or citation retrieval.

## Manual acceptance checklist (desktop and narrow mobile window)

- [ ] Landing screen readable; keyboard focus and controls work.
- [ ] Legal-help navigation available without uploading or consenting to analysis.
- [ ] Start is unavailable before consent or without private input.
- [ ] Live CA and NY samples reach fact confirmation.
- [ ] Real document mode requires local model; hosted providers cannot extract private notices.
- [ ] Agent labels change only after graph node updates; no fictional progress percentages.
- [ ] Unconfirmed facts never become a calculated date.
- [ ] Pending rule never appears as verified; live web evidence stays unverified.
- [ ] Urgent, court papers, unsupported location and unknown notice route to legal help.
- [ ] Unapproved/skipped templates have no export controls.
- [ ] Approved PDF/DOCX contain disclaimer, verify warning and edited text.
- [ ] Fictional exports are labeled; no demo persistence option.
- [ ] Delete session removes saved file (if opted in) and restores disclaimer gate.
- [ ] No external asset requests, no private state tracing, no unwanted persistence.

Optional local case saving preserves the existing explicit unencrypted JSON
workflow. The interface warns about this; leave it off with real documents.
Deleting a session cannot delete exported files or other copies on your device.
The interface's browser layout still needs a desktop/mobile visual check on
the actual hackathon machine.

## Release limits

CA/NY legal review, rule coverage, real document validation and legal applicability
remain pending. 100% fixture scores do not generalize to real notices. No promise
of legal outcome, representation, court filing, or guaranteed provider availability.

## Phase 12 engineering checks

The patch author ran the 23 new deterministic presentation and Streamlit AppTest
checks successfully, including actual graph pause/resume, sample integrity,
live-sample mode with mocked inference/retrieval, escalation, draft gates and reset.
The full suite passed 283 tests in scratch after applying the same
`deadline` dictionary-key compatibility correction previously made on the
developer's Windows machine to its stale local test copy. That test file was
restored and is not part of this patch. Offline evaluation passed 14/14.
Ruff checks passed on all new/changed Python files. The scratch runtime was
Python 3.12 with the pinned UI/graph packages; repeat on your supported Python 3.11
virtualenv. Browser pixel/layout review was not completed because the scratch
browser executable was unavailable. Actual Groq/Tavily responses were not
called during these new UI tests; the local smoke test and manual live sample
rehearsal remain required.

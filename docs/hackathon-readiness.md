# Phase 11 — End-to-end evaluation and hackathon readiness

EvictionShield AI provides legal information and navigation, not legal advice
or representation. These engineering checks do not certify legal accuracy.

## Install the patch

Apply on top of Phase 10.7 from the project root. Back up your local changes
first. No new dependencies, models, API keys or corpus rebuild are required
by this patch. Existing source manifests, reviewed-rule gates, .env, Ollama
adapter, Streamlit UI and real directories are unchanged.

## Evaluation sequence

Use your project Python 3.11 virtualenv. PowerShell examples:

```powershell
.\.venv\Scripts\python.exe scripts/check_env.py
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_eval
.\.venv\Scripts\python.exe -m eval.run_e2e
.\.venv\Scripts\python.exe -m scripts.hackathon_check --require-corpus
.\.venv\Scripts\python.exe -m scripts.security_check
```

The offline workflow runner exercises actual LangGraph, confirmation, planning,
research validation, aid, drafting and export. The LLM is scripted and the
retriever injects clearly fictional text in memory; this is not a measure of
actual model accuracy. It must report 14/14 passed on a working installation.
It reports required dependency failures rather than silently treating missing
tests as a pass. The existing component evaluation covers TEST-ONLY arithmetic.

| Scenario | Required behavior |
|---|---|
| CA pay-or-quit / NY rent demand | Pending rules produce no date; aid before drafts |
| CA cure-or-quit / NY termination | No guessed date; preparation templates |
| Low confidence confirmed | Pause for confirmation |
| Rejected facts / missing service / ambiguous location | Aid escalation, no drafting |
| Unknown notice / court papers / unsupported state | Aid escalation, no drafting |
| Skip drafts | Exports refused |
| Wrong-state source | No citations from the wrong state |
| Urgent fictional demo | Aid first, date explicitly synthetic |

The tests also cover fabricated citation selectors, edited draft approval,
pre-approval export refusal, explicit review warnings in DOCX/PDF, and
untrusted notice instructions. No case report stores notice text or identities.

## Live local inference and retrieval (optional; run explicitly)

With Ollama already running and the existing model configured:

```powershell
.\.venv\Scripts\python.exe -m scripts.llm_smoke_test
.\.venv\Scripts\python.exe -m eval.run_e2e --live-extraction --limit 2
.\.venv\Scripts\python.exe -m eval.run_e2e --live-extraction
.\.venv\Scripts\python.exe -m eval.run_live_workflow
```

Pilot uses the first two clean PDFs. Full extraction uses ten bundled synthetic
notices, including scanned PDFs and phone-photo-style images, and needs working
OCR. Field exact match uses typed values, includes failed documents in the
denominator, and excludes model-reported confidence. The small dataset is not
representative of real-world accuracy. Targets are engineering targets; the
command returns nonzero if any target is missed. Pilot is not a full evaluation.

The live workflow processes one CA and one NY fictional PDF, measures actual
extraction and location matches, and simulates a reviewer correcting against
known fixture truth before confirming. It uses local indexes and the local
model only. It fails if the case does not retrieve a cited excerpt, preserve
the no-deadline gate, pause for review, or export with warnings. A successful
workflow after corrections does not imply accurate extraction. Local-model
quality, OCR speed, internet fallback and legal accuracy are separate concerns.
Neither optional runner contacts Tavily or any hosted LLM.

## Public research and legal aid smoke tests

```powershell
.\.venv\Scripts\python.exe -m scripts.search_demo --state CA --topic pay_or_quit --research
.\.venv\Scripts\python.exe -m scripts.search_demo --state NY --topic rent_demand --research
.\.venv\Scripts\python.exe -m scripts.legal_aid_demo --audit
.\.venv\Scripts\python.exe -m scripts.review_deadline_rules
```

If a corpus is absent or corrupt, rebuild only that state. A partial corpus
is a warning, not a success claim of complete coverage. Current metadata does
not mean current law. If you intentionally want to test live fallback and have
the Tavily key configured, use the public-only existing smoke test:

```powershell
.\.venv\Scripts\python.exe -m scripts.test_web_search --state CA --research
.\.venv\Scripts\python.exe -m scripts.test_web_search --state NY --research
```

## Reports

- `eval/reports/offline.md`: existing component arithmetic and refusal evaluation.
- `eval/reports/e2e-offline.md`: scripted graph scenario checks and latency.
- `eval/reports/e2e-live-pilot.md`: optional small extraction pilot.
- `eval/reports/e2e-live-extraction.md`: optional ten-notice exact-match report.
- `eval/reports/e2e-live-workflow.md`: optional two-case actual-model/local-corpus workflow.
- `eval/reports/hackathon-readiness.md`: local prerequisites and data audits.

Reports are generated locally from actual results. The patch includes no
pre-populated success reports. A WARN means a limitation or configuration
still needs attention; a FAIL means fix or rerun. The readiness audit does not
verify runtime model connectivity or call providers. It treats review-pending
rules as warnings, not approved rules. `--require-corpus` fails for missing CA/NY
indexes; partial indexes remain warnings.

## Security and release limits

The source secret scan now skips legitimate local, untracked .env files but
flags them if tracked, and includes Tavily token patterns. It also flags
tracked private sessions and SQLite files without reading their contents.
This is a heuristic scan, not a full security audit. Run the existing test for
PII in logs and perform dependency auditing before a public release:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_release.py -q
.\.venv\Scripts\python.exe -m pip check
# Optional developer audit tool (already pinned in CI, not an app dependency):
.\.venv\Scripts\python.exe -m pip install pip-audit==2.8.0
.\.venv\Scripts\python.exe -m pip_audit -r requirements-dev.txt
```

Do not include .env, model outputs containing real PII, real notices, private
sessions or local keys in screenshots, reports or commits. The offline mode
does not demonstrate complete real-data performance. Live legal rules and
local protections remain review-pending. Do not treat any reviewed metadata
or synthetic calculation as legal approval. No provider availability guarantee.

## Manual app acceptance

Run `python -m streamlit run app/main.py` using the project interpreter.
Test disclaimer, normal and urgent demo, NY demo, unknown, court papers,
unsupported state, rejected/uncertain facts, and an uploaded fictional notice
with a pending rule. Check citation links and warnings, aid priority, review
and skip, export contents, session deletion, and a narrow viewport. For
real-mode upload use the bundled synthetic PDFs only. Complete the visual
redesign in Phase 12 and rehearse before the event.

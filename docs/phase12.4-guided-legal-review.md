# Phase 12.4 — Source-backed notice assessment and guided review

Apply after Phase 12.3. No additional packages, API keys or index rebuilds are
needed. The production CA and NY rule YAML files remain unchanged. This phase
does not create attorney approval or a legally verified deadline.

## Test and launch (Windows PowerShell, project root)

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_phase12_4_guided_review.py -v --tb=short
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_e2e
.\.venv\Scripts\python.exe -m streamlit run app/main.py --server.fileWatcherType none
```

On macOS/Linux use `.venv/bin/python`. The guide works in private and fast mode
without additional model calls, and the existing offline demo remains fictional.

## Exercise the review

Paste the fictional New York rent demand with 2026-12-09 service, 2026-12-23
printed date and 14 written calendar days. At confirmation, check the extracted
facts. Answer the delivery, housing and court-papers questions based on the
fictional scenario; choose Not sure if the document does not establish an answer.
Do not assume Good Cause paperwork exists just because the printed date and
period agree.

After confirmation, the notice date and elapsed calendar-day interval appear
above the source assessment and the specific unresolved questions. The New York
source describes a general minimum numerical period of 14 days for the
nonpayment proceeding specified in the statute. The comparison is numeric only;
it does not verify service, counting, the notice or an actual deadline.

Try the California pay-or-quit fixture as well. Its source guide describes
ordinary three-day notices and the counting exclusions. Do not convert a
calendar-day gap into court days. If the printed number is absent, no comparison
is made. If court papers are reported, the workflow escalates to legal aid and
does not compute a pre-court deadline or create drafts.

## Implementation

- The local source snapshots live under
  `knowledge/sources/{state}/assessments/{notice_type}.yaml`. They are research
  paraphrases with explicit chunk IDs, official URL, section, authority and lookup
  date. A Pydantic loader validates exact state/notice scope, unique references,
  the state's existing domain allowlist, and source age. The 180-day
  freshness cutoff is an engineering policy, not a statement about legal currency.
  Future, incomplete, invalid and stale snapshots are withheld.
- CA guidance was inspected through indexed official-site excerpts;
  NY statutory pages were opened directly. Every general legal source statement
  is linked in the UI. Neither snapshot is an approved rule or a legal opinion.
- The document date, calendar arithmetic, official source number, and actual
  reviewed legal calculation are separate. No source number feeds the rules
  engine. Only the existing reviewed YAML rules can authorize date arithmetic
  for a case-specific legal deadline.
- The questionnaire stores reported facts (yes/no/unsure) in the existing case
  state, not legal conclusions. The sources and questions are data-driven.
  If the notice type or state is edited, state-specific answers for the original
  scope are discarded. Start a new review to revisit the questions for a changed
  scope. No new PII or cloud calls are added.
- The legal applicability attestation is disabled when rule-review metadata is
  missing. Answering every question does not enable a blocked rule. Actual
  court papers route to legal assistance even when the tenant requests help
  without confirming other facts.
- A reviewed rule would still require the existing application-level attestation,
  confirmed facts and local applicability. Reported contradictory or unknown
  core questionnaire details block such a calculation.

## Remaining work

A qualified legal reviewer must check the exact substantive rule, statutory
version, triggering service event, counting/rollover method, applicable holiday
calendar and locality/exception coverage. See `docs/deadline-rule-candidates.md`
and `python -m scripts.review_deadline_rules`. The guide describes general source
information and organizes questions; it does not determine legal validity.

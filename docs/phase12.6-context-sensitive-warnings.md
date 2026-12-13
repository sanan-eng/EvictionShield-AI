# Phase 12.6 — Context-sensitive warning copy

This patch applies on top of Phase 12.5. No new dependencies. The rule YAML,
approval metadata, numerical deadline calculations, graph routing, privacy,
disclaimers, legal aid directories, draft approval and export gates are unchanged.
Only warning wording and presentation priorities change.

## What the user sees

- Entry screen: a calm introduction and the legal-information disclaimer.
  The legal help expander is still accessible before upload and includes guidance
  for users who already know they have court papers or a date approaching.
- Ordinary reviewed calculation: date and visible verification text, no generic
  urgent instruction. Calculation steps, sources, assumptions and review status
  remain available.
- Rule pending or a date withheld: a clear status and verification warning, with
  source research and detailed reasons when available. The user can use the
  available facts, legal sources and preparation steps; the app does not guess a date.
- Court papers: a targeted urgent alert as soon as identified; legal aid shown first.
  No claim that a pre-court calculator can establish a court response date.
- Reviewed date due within three days or past: urgent guidance and legal aid first.
- Confirmed printed requested date within three days or past: separate caution
  explicitly naming it as a printed date and not a verified legal deadline. This
  does not set a statutory date or change the engine's legal urgency flag.
- Unknown notice, unconfirmed facts or unsupported jurisdiction: a specific
  explanation and referral rather than a generic red error.
- Fictional walkthrough: simulated urgency remains clearly labeled fictional.
  Fictional dates cannot become real dates.

The three-day UI threshold is a prioritization heuristic, not a legal rule. It
uses the machine's local date; no tenant-specific calendar or law is inferred
from a printed date. Existing unresolved rules remain blocked.

## Test on Windows PowerShell

Back up changed files if you edited them, then extract the patch into the project
root. Activate your existing Python 3.11 environment or use its interpreter
directly.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_phase12_6_context_warnings.py -v
.\.venv\Scripts\python.exe -m pytest tests/test_phase12_ui.py tests/test_rules_engine.py -q
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_e2e
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

Manual checks:

1. Open the entry page; verify that the blanket "Do not wait for this tool"
   message is gone and the disclaimer and legal help link remain.
2. Offline walkthrough / California standard notice: confirm facts; no real-case
   urgency banner; the fixture date is clearly fictional.
3. Offline walkthrough / urgent: simulated urgent alert and legal aid above the
   date panel.
4. Offline walkthrough / court papers: targeted escalation and court-response
   review status, no duplicated urgent banners or drafting.
5. Private or fast mode with a synthetic notice confirmed, whose requested date
   is near or past: printed-date caution, separate from the legally reviewed date.
6. Private or fast mode with pending rule: legal deadline review status, sourced
   ordinary notice period where available and visible verification warning.

No legal claims or legal rule approvals were added in this phase.

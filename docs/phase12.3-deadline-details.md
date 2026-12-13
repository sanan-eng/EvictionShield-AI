# Phase 12.3 — Automatic notice timing

Apply this patch on top of Phase 12.2. No dependencies, keys, legal rule YAML
files, or knowledge indexes change. Keep your current environment.

## What changed

The document agent now returns locally extracted `DeadlineInputs` alongside
its existing `NoticeFacts`. This works in Ollama private mode, consent-gated
Groq fast mode, and the live fictional sample. Groq still receives only the
approved masked preview. No raw dates need to be sent to it to detect timing.

The confirmation form is prefilled with explicitly printed dates, written
day counts, and an explicit calendar/court/business-day unit when present.
The parser supports common labeled dates, headings, action-specific prose,
and explicit labels followed by a value on the next line. Missing,
unparseable or contradictory values remain blank for review.

Separately, the interface displays the arithmetic difference between the
service date and printed requested date, in elapsed calendar days (end
date minus start date). This is a document fact calculation only, not a
legal notice period, a response deadline, or a recommendation to wait.
It recalculates with confirmed edits; it is unavailable for missing or
reversed dates. A written day count is never populated from the calculated
gap. Weekends, holidays, service adjustments, and inclusive counting are
not applied to the gap. The legal engine still checks reviewed rules and
rejects a conflicting explicit day-count unit.

## Test on Windows PowerShell

From the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_phase12_3_deadline_details.py -v --tb=short
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_e2e
.\.venv\Scripts\python.exe -m streamlit run app/main.py --server.fileWatcherType none
```

On macOS/Linux use `.venv/bin/python` instead.

## Expected interface result for the fictional Oakwood example

Start a fresh case with your original fictional notice in both private and
fast mode. In fast mode, review the masked preview before consenting to send it.
Before editing the result:

| Field | Expected |
| --- | --- |
| Issue date | 2026-12-10 |
| Service date | 2026-12-11 |
| Delivery method | Personal |
| Claimed amount | 3000.00 |
| Printed requested date | 2026-12-17 |
| Written notice period | Blank (not stated unambiguously) |
| Written day-count unit | Not specified |
| Provisional calendar-day interval | 6 days |

Confirm only after checking the notice. The results should display the
confirmed calendar-day interval in a separate notice-timing panel. The
legal response deadline should still be **Not established** for the pending
production rules. Do not mark legal applicability confirmed unless a
qualified legal professional really confirmed it.

Try a second fictional example containing an explicit label like
`Notice period: 7 calendar days` in place of the missing written period.
The count and unit should be filled from that literal field, not inferred
from dates. This is a fictional extraction example, not California or
New York law.

## Limitations

Local recognition covers common, clearly worded patterns; unusual legal
language, complex layout, competing dates or OCR mistakes can still require
manual correction. Human confirmation and legal review are essential.
No new legal values are approved. No live Groq/Ollama benchmark was run here.

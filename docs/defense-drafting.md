# Phase 10.7: Defense preparation templates

Legal information only, not legal advice or representation.

The Defense Drafting Agent prepares three editable items: a neutral request
for clarification, a private evidence checklist, and private questions for legal
aid. It uses deterministic templates selected by confirmed notice type. It does
not generate defenses, court forms, legal assertions, payment promises, or a
response deadline. It does not send letters or contact organizations.

## Safety boundaries

- Supported state module, confirmed notice type, service date, delivery method
  and sufficiently confirmed jurisdiction are required.
- Unknown notices, court petitions/summons, unsupported states and missing
  critical facts go to referrals instead of drafting.
- Pending deadline review does not prevent optional factual preparation. The
  graph loads legal aid before presenting drafts. The date remains unavailable;
  no rule is approved or changed. Urgent referrals still appear first.
- Templates use the confirmed notice category, typed dates and a bounded
  claimed amount, never raw notice text or source passages. Names, recipient
  and contact details remain editable placeholders. The amount shown in a
  notice is not an admission that it is owed.
- All three templates are unapproved by default. The approval gate retains the
  original titles and warning metadata and applies only reviewed body edits.
  Skipping does not grant export permission. Both export formats include
  disclaimers and review warnings. Synthetic exports remain labeled.
- The app does not independently fact-check the tenant's own edits. Review
  them with qualified legal help; do not assume a letter satisfies a deadline.
- No LLM or network is used for drafting. No private file is created by the
  demo script. Existing opt-in storage behavior is unchanged.

## Tests

From the project root in PowerShell (use `python` on Unix with the activated
virtual environment):

```powershell
.\.venv\Scripts\python.exe -m scripts.drafting_demo --state CA
.\.venv\Scripts\python.exe -m scripts.drafting_demo --state NY
.\.venv\Scripts\python.exe -m scripts.drafting_demo --state CA --notice-type cure_or_quit
.\.venv\Scripts\python.exe -m scripts.drafting_demo --state NY --notice-type petition_summons
.\.venv\Scripts\python.exe -m pytest tests/test_defense_drafting.py -v --tb=short
.\.venv\Scripts\python.exe -m pytest tests/test_graph.py tests/test_deadline_review.py tests/test_agents.py tests/test_app.py -q
.\.venv\Scripts\python.exe -m pytest -q
```

In the app, test both synthetic demo and real-mode synthetic notice inputs.
For a confirmed CA/NY pre-court notice with pending rules, expect legal aid,
an unavailable deadline, cited research if available, and three unapproved
templates. Review the letter, leave the private checklist and questions for
personal use, approve the edits, and download DOCX/PDF. Check that both formats
retain the warnings. Repeat with the court-paper scenario: no drafts.

Production legal values and jurisdiction-specific review remain TODO_VERIFY.

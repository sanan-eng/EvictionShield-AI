# Production legal rule dossier (December 13, 2026)

This dossier records official-source research, not lawyer approval. The production rule
engine is disabled for an individual deadline unless all reviewed values, explicit
location, reviewed calendar, reviewer identity and review fingerprint are present.
The app remains usable as information/navigation support.

## California

- California Courts' tenant guidance:
  <https://selfhelp.courts.ca.gov/eviction-tenant/notice>
  ("How to figure out your deadline", indexed official material consulted Dec 13).
- California Courts' landlord procedural guidance:
  <https://selfhelp.courts.ca.gov/eviction-landlord/fill-out>
  ("Make sure your tenant's deadline passed", indexed official material Dec 13).
- Primary statute: <https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CCP&sectionNum=1161.>
  Direct full text not successfully retrieved in this environment; leave operative
  effective date and applicability pending.
- Service authority:
  <https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CCP&sectionNum=1162.>
  Direct current version needs independent review.
- Published statewide court schedules:
  <https://courts.ca.gov/about/court-holidays>
  See `rules/research/ca-published-calendar.yaml`. Compare against the particular local
  court, exceptional closures and any amendments. A published holiday list alone does
  not establish case-specific coverage.

The ordinary nonpayment notice period and starting/counting conventions already
recorded as candidates are supported by the court guidance. Do not use those
candidate values for a real-case deadline until the rule is independently reviewed.
The California tenant notice source now also targets the official deadline-information
heading so it can be retrieved as review-pending legal information.

## New York

- <https://www.nysenate.gov/legislation/laws/RPA/711> subdivision 2; official current
  page consulted Dec 13, 2026. Revision history label is 2024-12-13; current text and
  a future version effective June 15, 2034 are both displayed. The minimum 14-day
  demand is a sourced candidate, but the complete operative start date and special
  requirements are not independently reviewed.
- <https://www.nysenate.gov/legislation/laws/RPA/735> service requirements.
- <https://www.nysenate.gov/legislation/laws/GCN/20> general date computation.
- <https://www.nysenate.gov/legislation/laws/GCN/24> scheduled public holidays.
- <https://www.nysenate.gov/legislation/laws/GCN/25-A> deadline extensions; confirm
  application to the particular rent demand, rather than guessing about rollover.
- Court assistance outside NYC:
  <https://www.nycourts.gov/help/homes-evictions/answering-case-outside-nyc>
  and <https://www.nycourts.gov/help/homes-evictions/evictions-outside-nyc>.
  The geographic allowlist excludes the five borough counties, using the state
  county directory <https://www.ny.gov/counties> and NY Department of Health county
  map. It does not establish legal validity or the jurisdiction of a particular court.

## Release signoff

A qualified housing-law reviewer must review the operative statutes and amendments,
notice categories, applicability, service methods, local protections and exceptions,
and calendar dates for each activated rule. The reviewer must record the applicable
time interval and covered locations, their actual identity and date, plus a
fingerprint of the reviewed configuration. Review the cases against independently
derived reference answers. No check here verifies a reviewer's qualifications.
Do not enter an invented name or use an auto-generated fingerprint as approval.

```powershell
.\.venv\Scripts\python.exe -m scripts.review_deadline_rules --require-ready
```

The bundled CA and NY rule definitions intentionally fail this audit today.
A passing arithmetic unit test is not legal validation.

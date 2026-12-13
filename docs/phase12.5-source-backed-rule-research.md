# Phase 12.5 — Official-source deadline-rule research

Research date: 2026-12-13. **Source facts are not qualified legal approval.**
Legal information only, not legal advice or representation. Verify any real deadline
with qualified legal assistance; do not wait for this tool to seek help.

## Scope and source findings

This patch fills supported production *candidate* fields while retaining unresolved
TODO_VERIFY values and all legal-review gates. Only two pre-court notice types are
in scope, not court answers, eviction dates, or all eviction notices.

| Candidate | Ordinary period | Count | Start | Delivery scope |
|---|---:|---|---|---|
| CA pay_or_quit | 3 days | Court days | Following day | Completed personal service only |
| NY rent_demand | 14 days minimum | Calendar days | Following day | Completed personal service only |

For a confirmed completed personal-service event, the candidate arithmetic starts
the next day and adds zero separate delivery-extension days. No other service
method is supported. CA needs no extra rollover for a count already restricted to
open court days. NY last-day rollover remains TODO_VERIFY. Neither rule is approved.

### California

- [California Courts, Types of notices](https://selfhelp.courts.ca.gov/eviction-tenant/notice-types),
  section on the three-day nonpayment notice: identifies the ordinary notice and
  excludes weekends and court holidays. Indexed official excerpt.
- [California Courts, filling out forms](https://selfhelp.courts.ca.gov/eviction-landlord/fill-out),
  notice deadline guidance: begin counting on the day following delivery; exclude
  weekends and court holidays for this notice type. Indexed official excerpt.
- [CCP §1161](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CCP&sectionNum=1161.)
  and [§1162](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CCP&sectionNum=1162.)
  are controlling statutory references needing direct full-text review. Direct access
  failed in this research session; we do not assert that the entire statutory rule
  or current effective date was checked.
- [California court holidays](https://courts.ca.gov/about/court-holidays) and
  [Los Angeles Superior Court holiday schedule](https://www.lacourt.ca.gov/holiday/ui/),
  indexed 2026/27 schedules: the Dec 2026–Jan 2027 window lists December 25,
  January 1 and January 18 as scheduled holiday closures, in addition to weekends.
  The 2027 spring holiday listings disagree (March 31 versus April 9 in the
  indexed versions); do not extrapolate. Exceptional/local closures remain unresolved.

### New York

- [RPAPL §711(2)](https://www.nysenate.gov/legislation/laws/RPA/711): the full official
  text provides the ordinary minimum 14-day written demand before the relevant
  nonpayment proceeding. The page identifies a version effective until June 15,
  2034 and a future version; the revision label alone is not proof of the complete
  rule's operative start date. Related service and good-cause requirements matter.
- [GCL §20](https://www.nysenate.gov/legislation/laws/GCN/20) (full official text)
  provides the general day-counting convention, excluding the triggering day.
- [Martens v Bolt](https://www.nycourts.gov/reporter/3dseries/2025/2025_50516.htm)
  and [Blue Rio LLC v Mascary](https://www.nycourts.gov/Reporter/3dseries/2026/2026_50097.htm)
  are published trial-level decisions applying day counting to rent demands. They
  support counting the full 14-day period excluding the date of service; they are
  not a certification of binding statewide appellate precedent.
- [GCL §24](https://www.nysenate.gov/legislation/laws/GCN/24) defines public holidays.
  In the illustration window the ordinary listed dates are Dec 25, Jan 1 and
  Jan 18. This is not a court-closure calendar; special proclamations remain unchecked.
- [GCL §25-a](https://www.nysenate.gov/legislation/laws/GCN/25-A) provides a general
  last-day rule. Its application to this particular pre-court rent demand remains
  unresolved in this research. The demo refuses when the last counted day is on a
  weekend or listed public holiday rather than invent an extension.
- [RPAPL §735](https://www.nysenate.gov/legislation/laws/RPA/735) is relevant
  to service; the current service requirements and other applicable protections
  need independent legal review.

## Running the research demo

From project root in your existing activated Python 3.11 virtual environment:

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_source_deadlines --state ALL
.\.venv\Scripts\python.exe -m scripts.review_deadline_rules
.\.venv\Scripts\python.exe -m pytest tests/test_phase12_5_source_rules.py -v
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

In the app, select Offline walkthrough, open Official-source counting demonstration
(fictional), and choose a state/example. Examples run in plain Python using the
same counting primitive as the production engine. They use fixed fictional service
dates and a deliberately bounded published-calendar slice, not the user's actual
notice. The date is an illustrative final counted day, not a personal legal deadline.
The NY weekend/holiday-end cases and CA/NY outside-window cases produce no date.

The real-case results separately show the sourced ordinary notice period when the
confirmed jurisdiction and type match, alongside the notice's own dates and the
remaining checks. Neither this display nor the example changes the production gate.

## Remaining legal review and activation

The audit command must continue to say two blocked. The qualified reviewer should:

1. Read and confirm legal authority on the covered service dates (including primary
   CA statute text), verify the operative rule effective dates and source sections.
2. Confirm the exact scope, including city/county, service, longer notice periods,
   federal/state/local rules, rent regulation, special housing and exceptions.
3. Confirm the relevant holiday calendar and each closure/opening in the reviewed
   period, including local or extraordinary closures; resolve NY last-day policy.
4. Fill only the reviewed values in the respective production YAML; use the actual
   review date, qualified reviewer identity, verified source metadata and locations.
   See the existing review dossier and `scripts.review_deadline_rules --help`.
5. Record the fingerprint of the actually reviewed file following the dossier,
   rerun audits and tests, and validate representative legal scenarios with the reviewer.

The demo does not grant approval, modify reviewer fields, or validate any
user-specific deadline. Never use the demo as a workaround to approve actual cases.

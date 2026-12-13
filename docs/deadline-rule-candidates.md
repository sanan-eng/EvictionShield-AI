# Phase 10.5 — CA and NY deadline-rule review dossier

**LEGAL REVIEW PENDING — research notes, not executable law or case-specific advice.**
Legal information only; verify all deadlines with qualified legal assistance.
Research lookup date: 2026-12-13. Some sources were available through indexed excerpts
rather than a direct full-page fetch; this is not a certification of current law.
No qualified legal reviewer has approved these values. Phase 12.5 populates the
supported research-candidate period/counting fields in the production YAML files,
while keeping unresolved effective dates, calendar fields and NY rollover as
TODO_VERIFY. The rules are still blocked. See
[Phase 12.5 source-backed rule research](phase12.5-source-backed-rule-research.md)
for the newer source register and bounded fictional examples. The remaining
tables are the original review checklist, not a claim that all fields are still blank.

## California: ordinary residential pre-court pay-or-quit notice

Target rule: `rules/ca/pay_or_quit.yaml`. Narrow initial scope: personally delivered
notice of the exact reviewed period, reviewed city and county, and confirmed absence
of a different applicable deadline. Exclude other notice types, court summons,
longer notice periods, unresolved local/special housing protections and nonpersonal
service from automatic calculation.

| Rule field | Research lead for reviewer (not an approved value) | Source |
|---|---|---|
| period_days | Court guidance describes a three-day nonpayment notice. | CA1 |
| day_count | Court guidance excludes weekends and judicial holidays for curable nonpayment notices. | CA1, CA2 |
| start_counting | Court guidance counts from the following day; verify the precise triggering service event. | CA2 |
| delivery_adjustments | TODO_VERIFY all methods; do not infer mail extensions from procedural rules for other documents. First review personal service only. | CA3 |
| rollover / weekend_days | TODO_VERIFY the precise last-day rule and excluded days for this notice. | CA1, CA2, CA4 |
| effective_date | TODO_VERIFY the complete current rule and historical applicability; the judicial legislation summary reports an operative date of 2019-09-01 for the relevant AB 2343 changes, not necessarily the effective date of the entire current rule. | CA5 |
| judicial_closed / judicial_open / calendar | TODO_VERIFY year-by-year closures and any local orders, including across year boundaries; ordinary state/federal holiday libraries are not enough. | CA4 |
| locations and applicability | TODO_VERIFY exact city/county and applicable federal, state, local and housing-program exceptions. | CA1, CA3 |

### California source register (lookup 2026-12-13)

- **CA1:** [California Courts — Types of notices](https://selfhelp.courts.ca.gov/eviction-landlord/notice-types), section on unpaid rent. Indexed official court guidance.
- **CA2:** [California Courts — Fill out forms to start an eviction case](https://selfhelp.courts.ca.gov/eviction-landlord/fill-out), section on checking the notice deadline. Indexed official court guidance.
- **CA3:** [California Legislature — Code of Civil Procedure § 1161](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CCP&sectionNum=1161.) and [§ 1162](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CCP&sectionNum=1162.). **Direct full text not accessible in this research session**; controlling statutory text must be opened and independently verified by the reviewer.
- **CA4:** [Judicial Branch of California — Court Holidays](https://courts.ca.gov/about/court-holidays), 2026 and 2027 schedules (indexed official court page); verify the complete calendar, including separately observed or court-specific closures.
- **CA5:** [Judicial Council — 2018 Summary of Court-Related Legislation](https://courts.ca.gov/system/files/file/2018_legsummary.pdf), p. 9, AB 2343 entry. Official indexed publication; check subsequent changes and current law.

## New York: ordinary pre-court written residential rent demand

Target rule: `rules/ny/rent_demand.yaml`. Initial scope likewise limited to personal
delivery, exact reviewed printed period, reviewed location and specifically confirmed
applicability. Do not confuse the rent demand with a petition, an actual eviction notice,
or another notice with the same number of days. A longer or different printed notice
period must be reviewed separately.

| Rule field | Research lead for reviewer (not an approved value) | Source |
|---|---|---|
| period_days | RPAPL § 711(2) specifies a minimum fourteen-day written demand for the nonpayment proceeding described there. Verify the actual notice period, current version and exceptions. | NY1 |
| day_count / start_counting | GCL § 20 is the general calendar-day counting provision and excludes the triggering day. TODO_VERIFY its application to the specific rent demand. | NY2 |
| rollover | GCL § 25-a describes a general last-day extension. TODO_VERIFY whether and how it applies to this particular pre-court demand. | NY3 |
| delivery_adjustments | TODO_VERIFY completed service of the demand under the applicable provisions; § 735 discusses service of petition papers and cannot be mechanically transferred to a rent demand. First review personal service only. | NY1, NY4 |
| effective_date | TODO_VERIFY operative date and current version of all provisions, including changes to the demand requirements. The signed 2019 bill is a historical lead, not sufficient by itself. | NY1, NY5 |
| judicial_closed / judicial_open / calendar | TODO_VERIFY the applicable statutory public-holiday definition and observed-day treatment. Court closure schedules are not automatically equivalent to GCL public holidays. | NY3, NY6, NY7 |
| locations and applicability | TODO_VERIFY local law, good-cause notices, regulated/subsidized housing, federal requirements and other exceptions. | NY1 |

### New York source register (lookup 2026-12-13)

- **NY1:** [New York Senate — RPAPL § 711](https://www.nysenate.gov/legislation/laws/RPA/711), subdivision 2; the page contains versions with different future applicability. Full statute accessed.
- **NY2:** [New York Senate — General Construction Law § 20](https://www.nysenate.gov/legislation/laws/GCN/20), computation of days. Full statute accessed.
- **NY3:** [New York Senate — General Construction Law § 25-a](https://www.nysenate.gov/legislation/laws/GCN/25-A), last-day extension. Full statute accessed.
- **NY4:** [New York Senate — RPAPL § 735](https://www.nysenate.gov/legislation/laws/RPA/735), service and completion. Full statute accessed.
- **NY5:** [New York Senate — S6458 (2019), Housing Stability and Tenant Protection Act](https://www.nysenate.gov/legislation/bills/2019/S6458), signed-bill history. The exact effective-date provision for the current rule still needs review.
- **NY6:** [New York Senate — General Construction Law § 24](https://www.nysenate.gov/legislation/laws/GCN/24), public holidays. Full statute accessed.
- **NY7:** [New York Courts — Terms of Court Calendar & Holidays](https://www.nycourts.gov/about-us/terms-court-calendar-holidays), 2026 holidays (indexed official court page). Compare with the legally applicable calendar; do not automatically substitute.

## Activation workflow (maintainers and qualified reviewers only)

1. Leave the two executable YAMLs blocked while reviewing the sources.
2. Check the complete current text, effective dates, historical versions, service
   method, correct notice period, local scope, special housing conditions, weekend
   and holiday rules, and any amendments or temporary orders. Keep evidence and
   approval records outside case data. Use the source IDs above as research leads.
3. Review independent expected-date fixtures, including weekends, statutory/court
   holidays, month-end, year-end, expiry of calendar coverage, and incorrect service.
   Never use real tenant data. Arithmetic tests alone are not legal review.
4. After obtaining actual approval, fill every TODO_VERIFY in the target YAML with
   the approved values. Specify only the personal delivery adjustment and no default
   method for this release. Record real reviewer identity and date.
5. Set `holiday_calendar: reviewed_dates`. Specify verified weekend days, **every**
   excluded date in the coverage interval and any reviewed open-day overrides.
   The engine uses these dates instead of generic state holidays for production
   calculation. Choose the applicable calendar for the rule's counting mode.
   Do not guess dates or reuse a court calendar for a public-holiday rule.
6. Supply the following review metadata (template only; do not copy as approved):

   ```yaml
   reviewed_by: null
   reviewed_on: null
   review: null
   review_fingerprint: null
   # Actual signed-off review has these nested keys:
   # review:
   #   source_section: <approved statutory section>
   #   source_retrieved_date: <YYYY-MM-DD>
   #   calendar_source_url: <official calendar source URL>
   #   calendar_source_section: <specific provision or calendar section>
   #   calendar_retrieved_date: <YYYY-MM-DD>
   #   valid_from: <reviewed coverage start>
   #   valid_through: <reviewed coverage end>
   #   locations:
   #     - county: <approved county>
   #       city: <approved city>
   ```

   The primary `source_url` must be official and support the actual reviewed rule.
   Include records for the supplemental authority and assumptions supporting each
   field in the signed legal review. Use a bounded interval that covers service,
   every day counted, the outcome, and the current assessment date.
7. Only after sign-off, inspect the content fingerprint:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.review_deadline_rules --state CA --fingerprint
   ```

   Use NY for New York. The command is read-only; it does not grant approval.
   Record the displayed fingerprint in the reviewed file's `review_fingerprint`
   after comparing the entire normalized configuration to the reviewed contents.
   The hash detects later edits; it is not a digital signature or legal certification.
8. Run:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.review_deadline_rules --state CA --require-ready
   .\.venv\Scripts\python.exe -m pytest -q
   ```

   An accepted metadata audit is necessary but not enough: real cases also require
   user-confirmed notice type, actual personal delivery date, printed period,
   matching city/county, and confirmation from qualified legal help that the rule
   applies including exceptions. If a printed deadline differs, no date is shown.
   Court papers, other delivery methods, missing facts, unknown local exceptions,
   expired review coverage or changed YAML are refused. Never wait for a calculation
   before seeking legal assistance. Keep the research layer available on refusal.

## Current release status

- CA pay-or-quit: BLOCKED / TODO_VERIFY.
- NY rent demand: BLOCKED / TODO_VERIFY.
- All other notice rules: unsupported until reviewed rule data is added.
- Court papers: immediate escalation, not a pre-court calculation.
- Offline demo: synthetic dates only, never legal deadlines.
- The reviewed-calendar gate is generic and adding a jurisdiction uses data.
- The limited initial scope deliberately refuses delivery methods other than personal
  service until richer service-completion facts and approved rule handling exist.

### Run the synthetic engine demo
From the repository root (with Python 3.11 virtualenv):
```powershell
.\.venv\Scripts\python.exe -m scripts.demo_deadline_engine
```
This uses an invented temporary rule for fictional jurisdiction ZZ, five calendar
days and a fixed test date; neither CA nor NY YAML is touched.

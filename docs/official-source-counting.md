# Official-source-backed conditional notice counting — December 13, 2026

> Updated scope: the later statewide registry makes these ordinary conditional
> baselines available in all CA/NY counties. Local law remains unresolved.
> See [statewide coverage and independent review](statewide-coverage-independent-review.md)
> for current scope, the new CA cure count and signed external-review checks.

## What changed

The user authorized an information-only source-backed counting layer separate from
independent legal review. In real-notice mode the Planner tries the original reviewed
rule first. If that rule is unverified, it can use the static, researched
`rules/research/{ca,ny}.yaml` records and confirmed facts to produce a separate
`DeadlineResult.source_count.counted_date`. The original `response_deadline`
field remains empty unless the original reviewed-rule gate passes.

This is an estimate of the last counted day **under the cited ordinary counting
method and stated assumptions**. It is not a confirmed individual's legal deadline,
a court-answer date, an eviction date, a determination of valid service, a legal
opinion, or attorney approval. No automatic filing or extension is authorized.

The public sources were researched using web search; no paid Tavily calls or LLM
inference are needed to calculate the date. Existing Tavily search continues to
provide labeled unverified research; it cannot modify the curated YAML, activate a
rule, set reviewer metadata, approve a rule, or choose a date. Refresh the curated
data after a source change and rerun reference tests, rather than granting live
web content authority to change a legal calculation.

## Source provenance and limits

### California (ordinary pay-or-quit count)

- California Courts, [Types of notices](https://selfhelp.courts.ca.gov/eviction-tenant/notice-types),
  and [deadline counting guidance](https://selfhelp.courts.ca.gov/eviction-landlord/fill-out):
  the standard three-day nonpayment notice counts from the day after receipt,
  excluding Saturdays, Sundays and judicial holidays. Indexed official guidance
  consulted December 13, 2026.
- Cross-checked the [Judicial Branch calendar](https://courts.ca.gov/about/court-holidays)
  against [Los Angeles Superior Court's calendar](https://www.lacourt.ca.gov/holiday/ui/).
  Published 2026 scheduled holidays and the January 2027 portion agree. The later
  2027 spring entries disagree; the conditional count therefore stops after
  January 31, 2027. Exceptional closures and local law have not been resolved.
- The current full text of primary CCP sections 1161 and 1162 was not directly
  accessible in this research environment. No statutory effective date is invented.
  The conditional count is based on court guidance, not a claim of statutory
  review or verification of all exceptions.
- The enabled local scope is Los Angeles city, Los Angeles County.

### New York (ordinary written rent demand count)

- [RPAPL §711(2)](https://www.nysenate.gov/legislation/laws/RPA/711), current
  published version: minimum 14-day written demand. The page also includes a
  future version, and its revision label is not an operative effective-date finding.
- [General Construction Law §20](https://www.nysenate.gov/legislation/laws/GCN/20)
  describes counting calendar days excluding the starting day.
  [Blue Rio LLC v Mascary](https://www.nycourts.gov/Reporter/3dseries/2026/2026_50097.htm)
  applies that calculation to a rent demand in a trial-level decision. This is
  supporting authority, not a claim of binding statewide appellate precedent.
- [RPAPL §735](https://www.nysenate.gov/legislation/laws/RPA/735) is relevant to
  service; only user-confirmed completed personal service is within our count.
  [NYC Housing Court guidance](https://www.nycourts.gov/new-york-city-housing-court/starting-nonpayment-case)
  corroborates the minimum notice period.
- [GCL §24](https://www.nysenate.gov/legislation/laws/GCN/24) identifies public
  holidays. The [2026 NY state employee schedule](https://alis.dot.ny.gov/attendance_leave/2026_legal_holidays.cfm)
  corroborates dates such as the general election day; it is not a legal
  determination of a public holiday. July 3 is conservatively treated as an
  unresolved observed holiday. If the last counted day is a weekend or listed
  holiday, the engine refuses rather than assume the application of
  [GCL §25-a](https://www.nysenate.gov/legislation/laws/GCN/25-A) to rent demands.
  Intermediate weekends and holidays count normally. Extraordinary proclamations
  are not checked.
- Local conditional counting coverage is the listed NYC borough city/county
  combinations and Mount Vernon, Westchester County, not all New York locations.

## Activation requirements

- Confirmed supported notice category, actual service date, personal delivery and
  rental city/county. Explicitly no court papers and no reported special housing.
- Answer the notice-content checks in the review form. For CA: payment information
  is present; no additional non-rent charges reported. For NY: owner was not the
  server and Good Cause information was reported present. These are reported facts,
  not proof that the notice is valid.
- Written period matches the sourced count; a stated unit must match. A printed
  date, if provided, must agree with the standard count; conflicts stop it.
- Calendar and service/count date coverage: January 1, 2026 through January 31,
  2027 inclusive. The assessment date must also fall inside coverage and all
  source retrieval dates must be current (90-day maximum). No claim is made that
  the current published baseline was legally operative for every historical date.
- A future service date, missing facts, unknown special conditions, expired
  coverage, and unsupported or conflicting details result in an explanation and
  no calculated day.
- Qualified review and individual applicability are still separate, not silently
  inferred by the source count. The existing rule files remain pending. Never
  enter inaccurate answers just to obtain a count.

## Windows / PyCharm test instructions

Apply this patch over the consolidated production release candidate, not an older
phase ZIP. No new package, secret, API credit, model download or index rebuild
is required for this counting feature.

```powershell
.\.venv\Scripts\python.exe -m scripts.review_source_rules
.\.venv\Scripts\python.exe -m scripts.demo_source_estimates
.\.venv\Scripts\python.exe -m pytest tests/test_official_source_estimates.py -v
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

Use real-notice or no-model mode with a fictional document. Example input dates
and expected output for the fixed reference assessment of December 13, 2026:

| Reference | Service | Written period | Printed requested date | Conditional counted day |
|---|---|---|---|---|
| Los Angeles CA | 2026-12-11 | 3 court days | 2026-12-16 | 2026-12-16 |
| Manhattan NY | 2026-12-09 | 14 calendar days | 2026-12-23 | 2026-12-23 |

Sample answers in the test script are fictional only. They must match actual facts
for a real tenant. The audit `review_source_rules` validates current source-count
readiness; `review_deadline_rules --require-ready` intentionally continues to block
the independent legal review tier. No automated script grants legal certification.

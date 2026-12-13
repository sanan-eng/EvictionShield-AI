# Statewide coverage and independent legal validation — December 13, 2026

## What is supported

This update expands the separate conditional baseline tier, not the individualized
legal-deadline tier. The public inventory contains all 58 California counties and
62 New York counties, and all six existing document-classification categories
for each state. County names are checked against official geographic lists.
A city name is user-confirmed, not independently geocoded by this registry.
It does not establish what local ordinance applies.

| State | Notice category | Statewide baseline capability |
|---|---|---|
| CA | Pay or quit | Conditional standard 3 court-day count |
| CA | Cure or quit | Conditional standard 3 court-day count |
| CA | No-fault termination | Official source information; no generic deadline |
| NY | Rent demand | Conditional standard 14 calendar-day count |
| NY | Cure or quit | Official holdover guidance; no generic deadline |
| NY | No-fault termination | Official statutory notice tiers; no generic deadline |
| Both | Court summons/petition | Court-specific research and urgent aid; no pre-court count |
| Both | Unknown or cross-state label | Clarify; never borrow another notice rule |

Three ordinary counts cover all counties of their respective state **as
conditional statewide baselines**, assuming confirmed ordinary personal delivery
and all existing applicability checks. California uses the published statewide
scheduled judicial holidays; local or exceptional closures are not verified.
New York still refuses a last counted day on a weekend or unresolved public
holiday. All sources must remain fresh and the calendar is bounded to January
2026–January 2027. Review information and original sources are in
`rules/coverage/{ca,ny}.yaml` and `rules/research/`. Personal service, category,
written period, special housing, court papers and matching dates remain required.

The geographic denominator is not a denominator for the law. Hundreds of local
ordinances, federal and subsidized housing protections, tenancy-specific exceptions,
alternative service methods, court procedures and future rule revisions are not
fully enumerated. Do not describe this as 100% legal rule coverage.

## Independent validation workflow (no fabricated approval)

The default trust registry is **empty** and no detached approvals are included.
The former review fingerprint detected modifications but was not a signature.
Now reviewed calculations also require a detached Ed25519 signature bound to
the entire normalized rule, reviewer ID, jurisdiction, category, review date and
explicit review checklist. This uses the existing pinned cryptography dependency.

1. Export a public-only dossier from the project root:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.independent_review --state CA --notice pay_or_quit --packet eval/reports/ca-review-dossier.json
   .\.venv\Scripts\python.exe -m scripts.independent_review --state NY --notice rent_demand --packet eval/reports/ny-review-dossier.json
   ```

   These are not approval files. They contain the public rule, source inventory,
   metadata blockers and content hash; no tenant details.

2. Have an independent qualified housing-law reviewer examine the current
   primary law, effective dates, notice type, statutory service provisions,
   counting and calendar, local/federal exceptions, geographic scope, and tests.
   Resolve every TODO_VERIFY in a candidate, record actual reviewer name/date,
   review metadata and approved locations in the candidate rule YAML. A
   fingerprint can be printed with
   `python -m scripts.review_deadline_rules --state CA --fingerprint`.
   Copy the actual hash into review_fingerprint. It is not a signature.

3. A release administrator who is not the reviewing person independently
   verifies the reviewer's identity, credentials, jurisdiction qualifications
   and public-key ownership. Only then enroll the reviewer's Ed25519 public key
   in `rules/reviews/trusted_reviewers.yaml`. Required fields under reviewers:
   reviewer_id, name (exactly matches reviewed_by), public_key_hex (32-byte
   raw public key in lowercase hex), states, credential_reference,
   credential_checked_by, credential_checked_on, valid_through, active.
   These are public enrollment records, not private keys. Keep enrollment
   changes under separately controlled release access/version review. The app
   cannot authenticate a credential registry entry merely because it is typed
   into YAML. An administrator controlling the trust list and code is a trust
   boundary; do not allow untrusted users to change these files.

4. On the independent reviewer's own machine, with their own existing Ed25519
   PEM private key, run the signing utility only after the actual review:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.sign_independent_review --rule rules/ca/pay_or_quit.yaml --reviewer-id REVIEWER_ID --private-key PATH_TO_REVIEWERS_OWN_KEY --encrypted-key --output ca-signed-review.yaml --confirm-independent-review
   ```

   Use --encrypted-key for an encrypted PEM (recommended; prompts locally).
   The reviewer returns only the detached public signature file. Do not send,
   store, generate or commit the reviewer's private key in this project. A
   signature generated by the project maintainer under a fake identity is not
   independent review. The program does not grant legal approval.

5. Install the returned signature file in
   `rules/reviews/ca/pay_or_quit.yaml` (or the exact state/type path). Audit:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.independent_review --state CA --notice pay_or_quit
   .\.venv\Scripts\python.exe -m scripts.review_deadline_rules --require-ready
   ```

   The signature must match the rule's hash and state/type/date. Unenrolled,
   mismatched, revoked, expired or invalid signatures are rejected. Recompute
   and re-sign every changed rule. To revoke, administrator marks active false
   or removes the public enrollment. The UI rechecks real stored results before
   display and withholds stale dates and templates. The reviewed-rule calculator
   still requires case-specific applicability confirmation and reviewed local
   scope. A signed rule is not a professional review of a tenant's case.

## Tests and audit commands

```powershell
.\.venv\Scripts\python.exe -m scripts.audit_statewide_coverage
.\.venv\Scripts\python.exe -m scripts.audit_statewide_coverage --require-complete
.\.venv\Scripts\python.exe -m pytest tests/test_statewide_independent_review.py tests/test_deadline_review.py -v
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

The first audit measures all county reference calculations and classification
inventory. The strict audit intentionally exits nonzero for missing substantive
rule approvals, information-only categories or absent court calculations.
Even a passing finite inventory audit would not establish that all applicable
law has been captured. No genuine outside legal reviewer has signed these rules.

## Principal new official sources

- California county list: https://ohp.parks.ca.gov/pages/1068/files/Built%20Environment%20Resources%20and%20Archeological%20Resources%20Directories%20Users%20Guide%202026.pdf
- NY county list: https://www.ny.gov/counties
- CA Courts notice types: https://selfhelp.courts.ca.gov/eviction-tenant/notice-types
- California counting guidance: https://selfhelp.courts.ca.gov/eviction-landlord/fill-out
- CA termination types: https://selfhelp.courts.ca.gov/eviction-landlord/notice-types
- NY holdover notices: https://www.nycourts.gov/help/homes-evictions/holdover-notices
- NY RPL 226-c: https://www.nysenate.gov/legislation/laws/RPP/226-C
- NY RPAPL 711: https://www.nysenate.gov/legislation/laws/RPA/711
- NY outside NYC court guidance: https://www.nycourts.gov/help/homes-evictions/answering-case-outside-nyc

Sources researched December 13, 2026; retrieval date is not legal effective date.
Earlier source-specific pending questions remain unresolved. No new dependencies.

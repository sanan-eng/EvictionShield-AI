# Phase 10.6 — Source-checked legal aid navigation

EvictionShield AI provides general legal information and navigation, not legal
representation. A public-source check is **not** legal approval, a call to a
provider, confirmation that a service is open, or an eligibility determination.
The deadline engine's review gates and production TODO_VERIFY rule files are
unchanged.

## Directory and sources

Public official/provider listings were researched on **2026-12-13**. Some pages
were checked through indexed official-source excerpts rather than a successful
direct fetch; phone numbers and availability have not been independently
confirmed with providers. Every displayed resource carries its checked date,
source URL(s), geographic scope, description, contact instructions and eligibility
qualification. Source pages may change. Recheck before relying on them.

| ID | Scope / purpose | Checked public source(s) |
|---|---|---|
| ca_courts_legal_help | Statewide finder | [CA Courts legal help guide](https://selfhelp.courts.ca.gov/get-free-or-low-cost-legal-help) |
| ca_courts_self_help | Statewide court information, not representation | [CA Courts self-help services](https://selfhelp.courts.ca.gov/court-based-self-help-services) |
| ca_stay_housed_la | Los Angeles County hotline; narrower criteria apply to legal-service applications | [Stay Housed LA apply page](https://www.stayhousedla.org/get-legal-help), [LAFLA housing](https://lafla.org/get-help/housing-and-eviction/) |
| ca_lafla | Conservatively matched to Los Angeles, Long Beach and Santa Monica with matching LA County | [LAFLA intake](https://lafla.org/get-help/), [eligibility](https://lafla.org/get-help/qualify/), [eviction services](https://lafla.org/get-help/housing-and-eviction/) |
| ca_sf_edc | San Francisco eviction assistance | [EDC legal assistance](https://evictiondefense.org/legal-assistance-services/), [contact](https://evictiondefense.org/contact-edc/) |
| ca_san_diego_lassd | San Diego County eviction intake | [LASSD eviction assistance](https://www.lassd.org/resource/eviction-defense/), [eligibility and scope](https://www.lassd.org/how-we-can-help/) |
| ny_lawhelp | Statewide directory | [LawHelpNY search](https://www.lawhelpny.org/find-legal-help), [instructions](https://www.lawhelpny.org/how-use-website-legal-information-and-help) |
| ny_courts_homes | Statewide official court information, not representation | [NY Courts housing information](https://www.nycourts.gov/help/homes-evictions) |
| ny_nyc_tenant_helpline | NYC five boroughs | [NYC HRA tenant legal services](https://www.nyc.gov/site/hra/help/legal-services-for-tenants.page) |
| ny_housing_court_answers | NYC court navigation | [Housing Court Answers](https://housingcourtanswers.org/contact-us/), [NYC HRA](https://www.nyc.gov/site/hra/help/legal-services-for-tenants.page) |
| ny_eviction_defender | Non-NYC NY counties; explicit 57-county match | [LawHelpNY EvictionDefenderNY](https://www.lawhelpny.org/resource/evictiondefenderny-help-your-eviction-case), [state county list p.20](https://ccf.ny.gov/wp-content/uploads/2026/01/NYS-County-Data-Book-FULL-EDITION-01_12_26-ONLINE.pdf#page=20), [NY Courts](https://www.nycourts.gov/help/homes-evictions) |
| ny_lasnny | Fourth Judicial District counties only (conservative matching, not the full agency service area) | [LASNNY intake](https://www.lasnny.org/get-help/), [official court district provider list](https://www.nycourts.gov/courts/4th-judicial-district/4jd-legal-and-housing-assistance) |
| us_lsc_locator | National fallback locator | [LSC Find Legal Help](https://www.lsc.gov/about-lsc/what-legal-aid/i-need-legal-help) |

The local entries are **not** a complete listing of either state's providers.
Statewide locators cover navigation for other areas; nationwide navigation does
not make the deadline/research modules support additional states. We specifically
avoid assigning an outside-NYC program to an unknown county, or recommending
LAFLA as a guaranteed provider across every city of LA County. Borough aliases
are explicitly listed in the directory. The sources include the official NY
county register and NYC coverage information. County/city names are compared
exactly after case, spacing, period, and optional County-suffix normalization;
no fuzzy geography inference. County-only entries use the confirmed county;
entries with both county and city require both.

## Safety and privacy

- Agent reads local YAML, validates Pydantic models, and performs deterministic
  matching. No LLM, Tavily, network requests, location transmission, applications,
  automated emails, calls or appointment booking.
- State-specific entries require confirmed facts, a location confidence of at
  least 0.8 and no unresolved CONFIRM_LOCATION flag. Missing locality only permits
  statewide matches. Unconfirmed or unsupported locations get a national
  directory. Missing, corrupted or stale files fall back safely.
- Public source checks must be within the last 180 days and not future-dated.
  This is an engineering refresh policy, not a legal rule. Expired records,
  TODO_VERIFY entries, incomplete data, invalid URLs, mismatched state files and
  missing provenance are not shown as current source-checked contacts.
- Urgent deadlines and court papers prioritize appropriate intake contacts;
  this does not assert that a program is open or immediately available.
- No income threshold is computed, no right to counsel is inferred, and no
  application is auto-submitted. Eligibility is determined by providers.
  Court self-help and general referral directories are visibly separated from
  attorney intake. Hotline numbers are informational only, not emergency services.
- New state support for the directory is data-only: add a state YAML under
  data/legal_aid with an explicit allowed_domains list, source_checked records
  containing all required metadata and the actual check date. Keep unfinished
  entries TODO_VERIFY. The US catalog is reserved for nationwide fallback.
- Independently check source coverage, intake details and eligibility statements
  before updating the check date; do not fabricate dates, numbers or providers.
  Run the audit and tests after reviewing changes. An audit is not a live link check.

## Run from the project root

Windows PowerShell (inside the configured .venv):

```powershell
.\.venv\Scripts\python.exe -m scripts.legal_aid_demo --audit
.\.venv\Scripts\python.exe -m scripts.legal_aid_demo --state CA --county "Los Angeles" --city "Los Angeles" --urgent
.\.venv\Scripts\python.exe -m scripts.legal_aid_demo --state NY --county "New York" --city "New York" --urgent
.\.venv\Scripts\python.exe -m scripts.legal_aid_demo --state NY --county "Erie" --city "Buffalo"
.\.venv\Scripts\python.exe -m scripts.legal_aid_demo --state TX --county "Harris"
.\.venv\Scripts\python.exe -m pytest tests/test_legal_aid_directory.py -v
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

Unix: use `.venv/bin/python` in place of the Windows executable. The CLI case
context is synthetic, but displayed directory records are real public-resource
references. The CLI never contacts anyone. Expected initial audit is 13 current
source-checked records, 0 stale/pending and 0 invalid. A stale/invalid audit exits
nonzero. Fallback navigation remains available when its own metadata is current.

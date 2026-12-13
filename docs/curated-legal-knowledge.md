# Phase 10.4 — Curated CA/NY source corpus

Apply this patch after the Tavily contextual-research patch. It deliberately leaves
your graph fixes, Ollama gateway, .env, deadline YAML and aid YAML unchanged.

## Source catalog (checked December 13, 2026)

The manifest URLs and subject headings were identified using official websites
and indexed official pages. This is source curation, **not legal review**. Direct
downloads and current HTML/PDF layouts need to be confirmed by running the build.

| State | Enabled | Review-only | Scope |
|---|---:|---:|---|
| CA | 4 | 4 | Statewide plus city-specific Los Angeles example |
| NY | 3 | 5 | Statewide plus city-specific New York City example |

Enabled sources:

- CA Courts: https://selfhelp.courts.ca.gov/eviction-tenant/notice-types
- CA Courts: https://selfhelp.courts.ca.gov/eviction-tenant/notice
- CA Attorney General: https://oag.ca.gov/tenants
- City of Los Angeles Housing Department (PDF): https://housing.lacity.gov/wp-content/uploads/2023/06/LA-Renter-protections-Notification.pdf
- NY Attorney General: https://ag.ny.gov/publications/residential-tenants-rights-guide
- NY Attorney General (PDF): https://ag.ny.gov/sites/default/files/tenants_rights.pdf
- NYC HPD: https://www.nyc.gov/site/hpd/services-and-information/tenant-bill-of-rights.page

Only manifest-selected sections/physical pages enter the corpus. PDF selectors
include expected text markers to detect obvious page changes. The older CA consumer
alert and NY court guides, state statutes requiring version checks, and court-stage
or coverage-sensitive references are listed but disabled. See each review_note in
the YAML. NYC and Los Angeles are examples, not comprehensive local legal coverage.
Match only an explicitly confirmed city name (Los Angeles or New York City); unknown
or different locality never gets that city's resource. County fields are supported,
with no county-specific sources asserted yet.

## Windows PowerShell — install and test

1. Stop Streamlit and back up your modified project. Unzip into the project root
   (the folder that contains app, core, knowledge, scripts and tests).
2. Do not replace your .env. No new dependency or API key is needed. Keep existing
   Ollama/Tavily configuration and Python 3.11 .venv.
3. Run from the project root:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_knowledge --validate-only
.\.venv\Scripts\python.exe -m pytest tests/test_curated_corpus.py -v
.\.venv\Scripts\python.exe -m pytest -q
```

Expected manifest validation counts: CA 4 enabled/4 review-only; NY 3 enabled/5
review-only. Tests use synthetic texts and mock providers, not real tenant notices.

4. Build the two local indexes (this is the explicit public-data download step):

```powershell
.\.venv\Scripts\python.exe -m scripts.build_knowledge --state all
```

The first build may download BAAI/bge-small-en-v1.5 into the normal Hugging Face
cache. It runs on CPU only. It fetches public HTTPS pages/PDFs directly with a
robots check, sequential rate limit, no automatic redirects and bounded reads.
No Tavily credits are used. A missing robots.txt (HTTP 404) is treated as no
published restriction; other HTTP/network failures stop that source.

If only one state needs rebuilding:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_knowledge --state CA
.\.venv\Scripts\python.exe -m scripts.build_knowledge --state NY
```

Default strict mode refuses to publish an incomplete state build. A failed fetch
or section-selector mismatch is printed with the source ID and a safe error
category. Do not guess an alternate URL or broaden a selector. Inspect the official
page, update the manifest after checking content, and rebuild. If you want to
test the available sources while fixing an unavailable source, explicitly opt in:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_knowledge --state all --allow-partial
```

Partial indexes carry failure metadata and visible warnings. A state must still
produce at least one valid chunk. A failed build does not replace a previous
generation before publishing; an interrupted file publication is rejected by the
integrity checks. Stop the app during a rebuild.

5. Inspect and test the local corpus without Tavily:

```powershell
Get-Content knowledge/index/ca/catalog.json
Get-Content knowledge/index/ny/catalog.json
.\.venv\Scripts\python.exe -m scripts.search_demo --state CA --topic pay_or_quit
.\.venv\Scripts\python.exe -m scripts.search_demo --state NY --topic rent_demand
.\.venv\Scripts\python.exe -m scripts.search_demo --state CA --topic pay_or_quit --city "Los Angeles" --research
.\.venv\Scripts\python.exe -m scripts.search_demo --state NY --topic rent_demand --city "New York City" --research
```

The local-only smoke CLI displays provenance and result counts; --research also
calls the configured gateway (your local Ollama) to select IDs. It does not call
Tavily. It reports no legal conclusion if evidence is insufficient. The App and
local smoke load BGE from the existing cache only; repair a failed/missing model
by rerunning the online build.

6. Run the app:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

Use a synthetic notice with Offline synthetic demo unchecked; confirm its state,
notice type, location and service details. For a local-only app test, optionally
set WEB_SEARCH_ENABLED=false temporarily in .env (restore true afterward).
An eligible local result should show:

`CURATED OFFICIAL SOURCES — LEGAL REVIEW PENDING`

An unverified live fallback, if enabled and no eligible local result is found,
has the existing UNVERIFIED LIVE RESEARCH header. An incomplete or stale index
is never silently considered valid. The deadline may remain Not established.

## Generated files

```
knowledge/index/
  ca/
    chunks.json
    vectors.npy
    catalog.json
  ny/
    chunks.json
    vectors.npy
    catalog.json
```

The pre-embedded corpus persists normalized vectors and chunk metadata. The
existing small-corpus FAISS and BM25 ranking structures are built on demand
over the metadata-filtered subset, not serialized as separate ranker files.
This avoids ranking wrong-jurisdiction documents before filtering. The catalog
records the actual retrieval/build date, input source hashes, chunk counts,
manifest hash, vector hash and failures. Artifacts are size-bounded and loaded
without pickle; the manifest must match chunk provenance. Generated state
directories are gitignored, as are all existing private session artifacts.

Sources have audience, stage, notice-type and geographic tags. State, topic,
city and county are filtered before ranking. If no eligible ranked chunk
exists, the existing opt-in Tavily fallback uses only public state/notice keywords.
New source selection uses Gemma's evidence IDs, not model-written legal facts.
Known landlord-facing and court-stage URL paths are excluded from live fallback,
and obvious wrong-audience instructions, duplicate passages and Markdown wrappers
are filtered. These heuristics are not a semantic guarantee.

## Legal review and known limitations

- Official origin and integrity hashes do NOT establish legal applicability.
- All indexed chunks are pending legal review. Effective dates are left unset.
  The app shows actual retrieval dates, scope and pending-review labels.
- Source selection is deliberately sparse. No comprehensive statute, city, county,
  rent-regulation, tenancy-type, subsidized-housing or special-exception coverage.
- Statutes with TODO_VERIFY and older/mixed-version guides remain review-only.
  The source fetcher never reads disabled entries. Do not enable a source until
  its scope and applicability have been evaluated.
- The PDF parser uses an existing text layer; image-only source PDFs are skipped.
- HTML accordion templates, PDF pagination and content may change; real source
  downloads were not exercised in the development workspace. Source selectors
  and source coverage must be checked on the user's own machine.
- This patch doesn't change deadlines, legal aid, draft safety gates, graph,
  provider gateway or uploaded tenant-data persistence. No artificial legal rule
  values were inserted. Citation selection is not a legal-accuracy evaluation.

## Development verification

- 18 new unittest tests: 17 passed; one real FAISS/BM25 test skipped because
  those libraries were unavailable in the workspace.
- 16 prior contextual research tests passed.
- Five existing web/research/planner tests passed by direct invocation.
- Legacy HTML/tokenizer contract checks, compilation and manifest validation passed.
- Workspace runs Python 3.12 and lacks the pinned pytest/ruff/mypy,
  sentence-transformers and FAISS/BM25. Real corpus build was attempted and
  stopped at the missing embedding dependency. Run the commands above with the
  already-installed Windows .venv; full suite and live corpus checks are pending.

Suggested commit:
`feat(knowledge): curate CA and NY sources with scoped local retrieval`

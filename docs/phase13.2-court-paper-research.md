# Phase 13.2 — Court-paper escalation and contextual legal research

A court summons/petition classification, or an affirmative answer to the court-papers
question, routes to immediate legal aid. The original notice type and printed requested
date remain unchanged. Court-paper assistance adds a deterministic preparation checklist
and, only after explicit fact/location confirmation, court-specific research. It does
not invoke the pre-court deadline calculator, response drafting, or export approval.

## Sources and trust

- California Courts: https://selfhelp.courts.ca.gov/eviction-tenant/summons-complaint
- New York Attorney General: https://ag.ny.gov/publications/residential-tenants-rights-guide
  (Tenant Protections During Eviction section, statewide).
- New York Courts: https://www.nycourts.gov/new-york-city-housing-court/answering-case-nyc-housing-court
  (In General section, NYC only; city and county must match the NYC scope).

Source URLs and headings were checked against official-site search results on
2026-12-13. Legal review is still pending. The original source manifests now carry
court-stage tags, including section-level stage metadata for the mixed NY AG guide.
Outside NYC the NY statewide guide is currently the court research coverage; this
patch does not cover every court's local procedure.

Rebuild both local corpora after applying this patch; changed manifest hashes intentionally
invalidate earlier indexes. The primary retrieval ranks matching court-stage chunks.
When local evidence is unavailable, configured Tavily **Extract** requests only
exact manifest-approved public URLs and accepts only matching sections. No private
case text, service date, names, street address, amount, or city/county strings are sent
to Tavily. The query is not a broad web search. Enable both WEB_SEARCH_ENABLED and
WEB_EXTRACT_ENABLED and configure TAVILY_API_KEY for this fallback. The fallback
is labeled unverified and respects the existing allowlist; no snippets are promoted
to verified court guidance. No model is needed for the court research stage.

The research agent selects short sourced general-process excerpts and suppresses
timing, numeric case deadlines, and filing directions conservatively. A rejected
excerpt may produce source links without a substantive excerpt; navigation links
are not counted as retrieved citations. The official pages may contain information
beyond the application scope. Confirm requirements directly with legal assistance.
The app filters corpus warnings to the selected state. It does not store new case data.

## Windows PowerShell — from project root

Stop the running Streamlit server, extract the patch into the existing project, and
run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_phase13_2_court_research.py -v
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_e2e
.\.venv\Scripts\python.exe -m scripts.build_knowledge --state CA --allow-partial
.\.venv\Scripts\python.exe -m scripts.build_knowledge --state NY --allow-partial
.\.venv\Scripts\python.exe -m scripts.search_demo --state CA --court --research
.\.venv\Scripts\python.exe -m scripts.search_demo --state NY --court --city "New York" --county "New York" --research
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

The standalone search demo uses only the rebuilt local index. A partial corpus or
changed headings can prevent results; inspect the build output and use the app's
optional exact-URL fallback. No court deadlines are calculated; no filing is generated.

Use the same synthetic NY rent demand uploaded in earlier phases. Confirm the original
notice facts and its location. Run once with court papers reported **Yes**, and again
with **No**. In the first case, legal help precedes court-process research, the actual
observed research update is shown, and an evidence checklist appears. The printed notice
date remains distinct from the court response date. No court response draft is generated.
In the second case the pre-court workflow remains unchanged. Offline replay remains
fictional and does not fetch public evidence.

## Release notes

No added dependencies; no production YAML deadline rule approval or values changed.
No court date arithmetic or court filing generation is enabled. Tests use only fictional
facts and injected public-source samples. Live downloads/retrieval availability require
verification on the user's machine. Legal information only, not legal representation.

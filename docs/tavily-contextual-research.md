# Phase 10.2–10.3: Tavily Extract + contextual evidence selection

This patch is intended to be applied **after** EvictionShield-Tavily-patch.zip.
It changes no LangGraph nodes, rule YAML, existing state models, provider adapters,
gateway, installed dependencies, UI file, or personal .env.

## Apply on Windows (PowerShell)

1. Stop Streamlit. Back up your project/commit existing changes.
2. Extract the patch into the project root (the folder containing app, core,
   knowledge, scripts, and tests). Accept replacement of the matching patch files.
3. In your existing .env keep your API key private and add/update these values
   (do not duplicate the keys):

   ```dotenv
   LLM_PROVIDER=ollama
   LLM_MODEL=gemma3:1b-it-qat
   OLLAMA_MODEL=gemma3:1b-it-qat
   OLLAMA_BASE_URL=http://localhost:11434
   LLM_FALLBACKS=
   DEMO_MODE=false
   WEB_SEARCH_ENABLED=true
   WEB_EXTRACT_ENABLED=true
   ```

   Keep your existing TAVILY_API_KEY, TESSERACT_CMD, POPPLER_PATH and other settings.
   WEB_EXTRACT_ENABLED is false by default. Both web flags and the key are required
   to make the extraction request. The offline demo remains offline. No new pip
   packages are required: the implementation uses the existing stdlib HTTP
   transport, PyYAML and Pydantic.

4. Run from the project root:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/test_contextual_research.py tests/test_web_research.py tests/test_agents.py -q
   .\.venv\Scripts\python.exe -m pytest -q
   .\.venv\Scripts\python.exe -m scripts.test_web_search --state CA --research
   ```

   Optional separate NY smoke (uses another search/extract allowance):

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.test_web_search --state NY --research
   ```

   Each explicit web smoke sends only a fixed public state/notice topic. It prints
   source provenance, the number of extracted passages, the selection mode,
   citation count and rejected selections. If 0 passages were extracted but
   search snippets exist, the snippet fallback was used. If AI selection is
   unavailable, inspect your Ollama setup with the existing llm_smoke_test script.
   A smoke test is not a legal-accuracy or recall evaluation.

5. Launch:

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app/main.py
   ```

   Leave Offline synthetic demo unchecked. Use a fictional notice only.
   Confirm notice type, state, service date and delivery method accurately.
   On the rights screen expect unverified excerpts with numbered source references,
   not a claim that the tenant qualifies for a particular defense.

## Implementation

- One basic search request, up to five results, per session-local retriever.
- When opted in, up to three unique HTTPS allowlisted URLs from that search go
  through one basic Extract request. Returned URLs must match the requested URLs.
  No API redirects or unbounded response reads. Extraction failures fall back to
  the available original snippets, without retrying or increasing the call budget.
- Extracted page text is processed in memory into short heading-aware paragraphs,
  ranked using confirmed notice-type keywords. The local corpus remains first.
- The model receives the confirmed state and notice type only, plus public text
  and short passage IDs. No tenant name, address, amount, service date, or raw notice
  is sent to Tavily or included in the research prompt.
- The model selects at most three IDs via a strict schema. Code resolves IDs,
  drops unknown/duplicate identifiers, and renders source text and citation
  metadata. It never uses generated legal claims or calculated dates. Known
  prompt-injection patterns and obvious court-form instructions are excluded.
- On model failure the deterministic fallback is visibly labeled. On an explicit
  model refusal, the app shows review links without a legal conclusion.
- All live results remain live_unverified, even from an official site. Exact
  source excerpts (with whitespace/markdown normalization) are not semantic
  verification that the source applies to the case. Keywords and injection
  heuristics are not complete relevance or security guarantees.
- No tenant data is persisted; session-local cache avoids duplicate web calls.
  The request budget is per retriever/session, not an account-wide quota.

Tavily API reference:
https://docs.tavily.com/documentation/api-reference/endpoint/extract

## Limitations and legal-review items

The source allowlists remain CA/NY. Retrieval does not establish local city/county
exceptions, an effective legal rule, a binding response deadline, or eligibility for
a defense. Tavily is a third-party extractor; the app validates its returned URLs
but does not independently audit upstream fetches. Long paragraphs, tables,
nonstandard markup, and non-English content may be omitted. The model chooses
verbatim evidence rather than generating ungrounded plain-language legal prose.

All rule values and aid entries marked TODO_VERIFY remain unresolved. No live page
automatically updates a rule or legal aid directory. Deadline and drafting gates
remain unchanged. No claim of live Gemma accuracy is made before the local smoke
and extraction eval.

## Tests run during patch development

- 16 deterministic targeted unittest tests passed, using mock transports/provider.
- Five existing tests from test_web_research.py and test_agents.py ran directly
  and passed, including refusal to calculate unverified legal rules.
- Python compile checks passed.
- The provided workspace ran Python 3.12, lacked pytest/ruff/mypy and could not
  download pytest due to network timeout. The full suite and pinned Python 3.11
  check must therefore be run in your local environment. No real Tavily key or
  Ollama server was exercised here.

Suggested commit:
`feat(research): add bounded Tavily extraction and grounded evidence selection`

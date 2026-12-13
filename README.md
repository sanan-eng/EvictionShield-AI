# EvictionShield AI

A locally run, open-source multi-agent eviction information and navigation assistant
for California and New York. This consolidated release candidate includes the actual
document, jurisdiction, research, deterministic deadline, drafting and legal-aid
workflow. It is **not restricted to fictional demo mode**. It is not certified for
unsupervised production use: independent legal review of rules, complete corpus builds,
a representative live extraction evaluation, and operational/security signoff remain.

**Legal information only, not legal advice or representation.** Printed dates, arithmetic
intervals, official-source excerpts and reviewed legal dates are separate concepts.
Do not rely on an unreviewed date as your legal deadline. Court papers are handled
separately with prioritized legal assistance and contextual sources.

## Official-source conditional counting

The Planner now offers a separate **official-source-backed standard counting estimate**
when narrowly scoped, confirmed facts and published source data match. It is not a
verified individual legal deadline. No attorney approval is required to display this
conditional information, and no attorney approval is represented. See
[official-source counting](docs/official-source-counting.md) for scope, calendars,
sources, and test commands. The independent reviewed-deadline gate remains separate.

## Local setup and release checks

Read [the production release guide](docs/production-release-guide.md) for exact Windows
and Unix commands, storage and privacy changes, release conditions, and how to use
the real-notice workflow with or without a model. The release evidence is in
[production release evidence](docs/production-release-evidence.md).

1. Open the project in PyCharm Community using a Python 3.11 local `.venv`.
2. Run `python tasks.py install` (installs CPU Torch first on Windows/Linux).
3. Copy `.env.example` to `.env` only if you have not already configured it. Choose
   your locally available Ollama and/or hosted model, set OCR paths and Tavily
   configuration, and keep secrets outside version control.
4. Run `python scripts/check_env.py` and `python -m pytest -q`.
5. Build both state indexes: `python -m scripts.build_knowledge --state all`.
6. Start the app: `python -m streamlit run app/main.py`.
7. Run the consolidated release audit:
   `python -m scripts.release_audit --build --live`.
   Unmet gates deliberately return nonzero. No automated check grants legal approval.

## Architecture

```mermaid
flowchart TD
    A[Local document or manual entry] --> B[Document Agent]
    B --> C[Jurisdiction Agent]
    C --> D[Human fact confirmation]
    D --> E{Court or unsupported?}
    E -->|Court or unsafe scope| F[Legal Aid and scoped court research]
    E -->|Supported notice| G[Legal Research Agent]
    E -->|Supported notice| H[Deterministic Deadline and Planner]
    G --> I[Plan review]
    H --> I
    I --> J[Legal Aid]
    J --> K[Drafting Agent]
    K --> L[Human approval]
    L --> M[DOCX or PDF export]
```

See [architecture](docs/ARCHITECTURE.md), [adding a state](docs/adding-a-state.md)
and [legal rule dossier](docs/production-legal-review.md). The following historical
engineering notes document how capabilities evolved; the consolidated guide supersedes
any old setup, demo defaults, test counts or release claims. No legal rule values in
synthetic fixtures are real law.

License: Apache-2.0.

## Phase 1: synthetic pipeline

Run `python -m scripts.run_pipeline_demo` from the project root after installation.
The demo automatically supplies both human confirmation responses. All dates are
fixed fictional fixtures, not legal calculations. No real documents or API keys
are accepted. Run `python -m pytest` for routing and model tests. Rule sources,
effective dates and legal aid records remain TODO_VERIFY. The in-memory graph is
not intended for production use.

## Phase 2: deadline engine

`rules.engine.compute(facts, jurisdiction)` requires confirmed facts from its caller.
It raises `MissingFactsError` with `.questions` or `UnverifiedRuleError` for incomplete
rules. CA and NY YAML templates are intentionally blocked. Test-only rules are generated
in pytest temporary directories and require explicit `allow_test_rules=True`.
Counting starts on or after service as configured; delivery extensions are applied after
base counting, then rollover. Court-day overrides take precedence over the state holiday
calendar. These are configurable arithmetic semantics, not verified legal rules.
The Phase 1 planner remains synthetic until integration in a later phase.
Run `python -m pytest tests/test_rules_engine.py -v` from the root.

## Phase 3: LLM gateway

Copy `.env.example` to `.env`, choose `LLM_PROVIDER`, set its model via
`LLM_MODEL` or provider-specific `*_MODEL`, and supply hosted API keys.
`LLM_FALLBACKS` is a comma-separated ordered list of provider names.
Ollama requires a locally installed server and explicitly selected downloaded model.
Run `python -m scripts.llm_smoke_test` to send a harmless synthetic request to
all configured providers. Run `python -m pytest tests/test_llm_gateway.py` offline.

Use `Gateway.complete(task, Schema, extraction=True)` for extraction. Hosted private
requests are blocked unless a trusted redactor is injected into Gateway. The actual
notice redactor is not implemented in this phase. Never mark tenant data public.
The `public_synthetic=True` flag is only for public synthetic fixtures. Cache is
optional and disabled by default; `Cache()` is memory-only, and `Cache(path)` is
explicit persistent opt-in for public synthetic data only (not encrypted).
No raw payloads are logged. JSON repair strips code fences; invalid outputs are retried.
Provider adapters use OpenAI-compatible HTTP endpoints; live compatibility is unverified.

## Phase 4: safety primitives

Run `python -m pytest tests/test_safety.py tests/test_llm_gateway.py --cov=core/safety --cov-report=term-missing --cov-fail-under=85`.
Use `Redactor().redact(text, known_fields)` locally; retain the returned object only
in session memory and send only its `text`. Restore approved output locally using
`restore`. Unknown names and unusual identifiers may evade detection; do not treat
regex redaction as a guarantee. The Detector protocol supports future Presidio integration.
The gateway frames tasks as untrusted JSON data and strips suspicious lines. Preserve
original evidence locally. Filtering is heuristic, not a security boundary.
Use strict Claim records and validate_claims against IDs from actual retrieval, never
model-supplied IDs. Reference validity does not establish semantic support. Reports
are local-only and must not be logged. Real agent integration remains pending.

### Phase 5 document components
Run `python -m eval.generate_notices` and `python -m eval.run_extraction_eval`
from the root after configuring a provider. The evaluator uses synthetic notices only.
Real notice text is restricted to local inference, even after best-effort redaction.
The ZIP table is a tiny demonstration lookup, not verified jurisdiction coverage;
all matches require confirmation. The graph still uses synthetic stub entry points.
Vision is an injection interface only; a concrete local vision adapter is pending.
OCR uses the Tesseract executable directly to avoid mutable global configuration.

### Phase 6: public knowledge index

Populate `knowledge/sources/ca/manifest.yaml` (or NY) with `state` and `sources`, each entry containing `url`, `authority_level` (statute, court, legal_aid), `topic_tags`, and optional `effective_date`. No legal sources are supplied yet. Use public HTTPS sources only; robots failures and redirects stop ingestion. Build and query from root:

```sh
python -m knowledge.ingest.build knowledge/sources/ca/manifest.yaml knowledge/index/ca
python -m scripts.search_demo "notice information" --state CA
python -m pytest tests/test_retrieval.py -v
```

The first build downloads BGE-small weights. CPU batches of 16; normalized vectors and JSON metadata are persisted, with FAISS and BM25 rebuilt on filtered subsets at query time. Live search and reranking are injectable interfaces, not configured external services. Only public non-PII queries may be used. Live snippets are unverified and never deadline rules. PDF sections currently use page labels. No production corpus or model benchmark is available yet.

### Phase 7
`build_graph(demo=False, retriever=..., gateway=...)` accepts a CaseState with locally extracted facts and resolved jurisdiction. Confirm facts at the existing gate. The default demo graph retains fixed synthetic dates. Unverified deadlines stop drafting and route to aid. Research selects verbatim excerpts only; configure a local gateway or trusted redactor for hosted research. Directory YAML entries require status `verified`, reviewed_on and URL; placeholders are excluded. No court filings are generated. Run `python -m pytest tests/test_agents.py -v`. Graph runtime verification requires LangGraph.

## Phase 8 local interface

From the repository root with the Python 3.11 virtual environment and pinned dependencies installed:

```bash
streamlit run app/main.py
```

Accept the disclaimer, choose offline synthetic demo, start review, confirm facts,
edit and approve drafts, then download DOCX or PDF. The normal demo replays a bundled
synthetic structured response; other scenarios use deterministic fixtures. No API keys
are needed. Dates are fictional. Real mode requires a configured local Ollama model,
and uses only verified rules and curated indexes when available. No real deadline can
be calculated from the current TODO_VERIFY templates. Uploads are processed in memory.
Optional Save case writes an unencrypted JSON snapshot to private_sessions/; delete
while the session is active to remove it. After closing the session, remove saved files
manually. Downloads are outside application deletion control. Do not use real tenant
information for the hackathon. UI and graph runtime verification remains pending.

## v0.1.0 release candidate

Open the extracted project root in PyCharm Community. In Settings > Project > Python Interpreter create a local `.venv` using Python 3.11. Open the PyCharm terminal, verify `python --version`, install CPU PyTorch as described above, then run `python tasks.py install`. Copy `.env.example` to `.env`, keep `DEMO_MODE=true`, and run `python scripts/check_env.py` then `streamlit run app/main.py`. Open http://localhost:8501. Install Tesseract for scans; configure its path if needed. The offline demo needs no model keys after dependencies are installed.

```mermaid
flowchart TD
 A[Local document extraction] --> B[Jurisdiction lookup]
 B --> C[Confirm facts]
 C --> D[Legal research]
 C --> E[Deterministic planner]
 D --> F[Safety routing]
 E --> F
 F --> G[Legal aid]
 F --> H[Draft review]
 H --> I[Approved export]
```

Run `python tasks.py eval` for offline component metrics, or `python -m eval.run_eval --live-extraction` for actual synthetic-notice model accuracy. Reports are in `eval/reports/`. Run `python scripts/security_check.py` for a limited secret-pattern scan. Optional tracing: install `requirements-tracing.txt`, configure Langfuse credentials and explicitly set `LANGFUSE_ENABLED=true`. Only fixed status and timing metadata are sent; no prompts, responses or tenant identifiers are included by this integration. SDK behavior is unverified. Disable tracing for private use.

See [release checklist](docs/release-checklist.md), [state expansion](docs/adding-a-state.md), [legal review](docs/legal-review-guide.md), and [demo script](docs/demo-script.md). Legal information only, not legal advice or representation. Real rules and aid directories remain TODO_VERIFY; manifests are empty. Live providers, native retrieval, graph and UI runtime, static analysis and dependency audit are not verified. The demo is fictional. No production readiness is claimed.

### Statewide baseline coverage and independent review

All 120 CA/NY counties are in the geographic inventory. Ordinary CA pay-or-quit,
CA cure-or-quit and NY written rent-demand reference counts can run statewide
under explicit assumptions; other recognized categories have sourced guidance or
clarification/escalation. The signed independent-review workflow is separate and
has no enrolled reviewers or approvals by default. See
[Statewide coverage and independent review](docs/statewide-coverage-independent-review.md).
Run `python -m scripts.audit_statewide_coverage` to measure the baseline.

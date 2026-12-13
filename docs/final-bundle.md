# Final consolidated EvictionShield AI source bundle

December 13, 2026 — release candidate, not independent legal certification.

This single directory combines the full consolidated release, official-source
deadline counting update, and statewide coverage / independent validation update.
It replaces the separate patch chain. All 234 original files are included, with
this one additional handoff document.

## Open and run on the existing Windows laptop

Extract the top-level `EvictionShield-AI` folder. To upgrade an existing project,
first back up the existing directory and then merge the extracted folder contents
into the existing project. The archive deliberately excludes .env, .venv, API keys,
local case data, generated indexes and caches; retain your existing environment
and user data safely. Do not overwrite your private configuration with examples.

From the existing project root in PyCharm's PowerShell terminal:

```powershell
.\.venv\Scripts\python.exe tasks.py install
.\.venv\Scripts\python.exe scripts/check_env.py
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.audit_statewide_coverage
.\.venv\Scripts\python.exe -m scripts.llm_smoke_test
.\.venv\Scripts\python.exe -m scripts.build_knowledge --state all
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

If using a fresh directory, create the Python 3.11 environment with
`py -3.11 -m venv .venv` and create .env from .env.example, filling in your own
credentials and local executable paths. For the existing configured project,
keep .env unchanged unless an intentional configuration adjustment is required.
The rebuild step fetches public sources; rebuilt indexes are not shipped in this
archive. A partial corpus must remain identified as partial. Demo mode is available
without the online index, but must use the fictional demo workflow.

## Consolidated changes

- Local PDF/image/text processing and masked fast extraction with Groq and Ollama.
- Six-agent LangGraph flow, confirmation and approval gates, court-paper escalation.
- Curated sources, hybrid retrieval, Tavily public-source fallback and citation controls.
- Deterministic conditional standard notice counting and separate reviewed deadlines.
- Geographic registry for 58 California and 62 New York counties.
- Conditional CA ordinary pay-or-quit and cure counts; NY ordinary rent-demand count.
- Source guidance, legal aid, action plan, editable letter/checklist and exports.
- Independent reviewer trust list and detached Ed25519 signature verification.
- Contextual warnings, streamlined UI, encrypted opt-in storage, tests and eval guides.

## Bundle verification

Executed on the assembled copy with Linux Python 3.12.16 and available test
dependencies: 535 passed, 1 upstream LangGraph deprecation warning (26.09 seconds).
Ruff: lint passed; 144 files formatted. Heuristic secret/private path scan:
none detected (no Git index available; not a comprehensive security audit).
The statewide conditional reference audit and source-count reference audit also
passed. There are 178 passing county/rule baseline references across the two states.
These are test results, not accuracy guarantees or legal approval.

Windows Python 3.11 setup, live provider responses, current index builds, all local
legal exceptions, actual independent reviewer signatures, representative real-world
evaluation and deployment security validation remain to be checked. Existing
historical release and evaluation reports in this directory describe earlier
snapshots; see the current tests and audit scripts for current evidence. No outside
reviewer signature was created or assumed for the release.

See README.md, docs/official-source-counting.md and
docs/statewide-coverage-independent-review.md for current legal coverage,
safeguards, source freshness and limitations.

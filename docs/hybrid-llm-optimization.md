# Phase 11.1 — Hybrid LLM optimization

Apply after Phase 11. This phase keeps genuine tenant document extraction
local, allows Groq to select evidence from public research, and adds an
explicit benchmark on the original bundled synthetic notices. All legal
rules and review gates remain unchanged.

## Dependency and configuration

Groq now uses the `requests` HTTP transport because the user's standard
urllib requests returned HTTP 403, while a requests model-list GET succeeded.
The actual Groq POST still needs verification on the laptop. Requests was
already installed there as a transitive dependency; it is now pinned directly
to 2.34.2 (Python 3.10+ supported). No large dependency or model is added.
The Ollama adapter, existing local environment check fixes, and Tavily
transport remain unchanged.

PowerShell from the project root:

```powershell
.\.venv\Scripts\python.exe -m pip install requests==2.34.2
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_env.py
.\.venv\Scripts\python.exe -m scripts.llm_smoke_test
```

Keep your actual existing keys and OCR paths. Configure the provider:

```dotenv
LLM_PROVIDER=groq
GROQ_MODEL=openai/gpt-oss-20b
GROQ_API_KEY=your_existing_key
LLM_FALLBACKS=ollama
OLLAMA_MODEL=gemma3:1b-it-qat
OLLAMA_BASE_URL=http://localhost:11434
```

Do not paste your API key into this documentation or chat. Retain your other
.env settings. If Groq is unavailable, use LLM_PROVIDER=ollama and an empty
LLM_FALLBACKS. The offline demo does not require either provider.

## Provider and safety decisions

- Groq POST uses normal HTTPS certificate verification and rejects redirects.
  Errors contain only safe status codes, no prompt or response bodies.
- GPT-OSS 20B and 120B use native strict JSON schema for compatible schemas.
  A limited schema projection closes properties, makes fields required and
  retains nullable types; the original Pydantic contract still validates
  all responses. The NoticeFacts confidence map becomes fixed field keys.
  Other open-ended schemas use JSON object mode. A strict request rejected
  with HTTP 400/422 gets one bounded JSON-object retry; auth/access/rate-limit
  errors do not downgrade. Smoke success confirms validated output, not
  necessarily native-strict acceptance.
- 4xx access errors fail over without repeated identical attempts (429 uses
  existing bounded rate-limit backoff). Groq-first with Ollama fallback
  applies to eligible public research. Real notice inference filters out
  every hosted provider, even if the hosted provider is configured first.
  If local inference cannot complete, the app stops rather than sending
  private data to cloud.
- The hosted research branch sends only retrieved public excerpts, public
  state/notice-type context and evidence IDs. It redacts detected contact PII
  before transmission, never includes confirmed tenant names, rental address,
  service date or balance, does not cache real case content, and only accepts
  evidence IDs that map to retrieved chunks. Redaction is best-effort.
- Exact, uniquely labeled fields in locally extracted notice text may correct
  model errors (name, address including ZIP, date, enum, reason and amount).
  No fixture truth or filename is used in this validator. Conflicting labels,
  ambiguous dates, ungrounded text and unlabeled service facts remain missing.
  It intentionally favors refusal for complex layouts; the user can manually
  fill or correct fields in the existing confirmation screen. No LLM or
  validator computes a legal deadline. Confidence values are heuristics,
  not calibrated probabilities or legal certainty.
- A private genuine notice still uses the local model and may take similar
  time to the previous implementation. Only public research and explicit
  fictional model benchmarking use cloud inference. Stronger schema validity
  does not imply more accurate legal facts.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_phase11_1_hybrid.py -v --tb=short
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_e2e
.\.venv\Scripts\python.exe -m scripts.security_check
```

Expected: 21 new tests and 14/14 offline workflow scenarios after installing
the pinned dependency in the validated Python 3.11 environment.

## Benchmark (explicit remote inference on original fictional files)

Start with Groq only to confirm speed and extraction:

```powershell
.\.venv\Scripts\python.exe -m eval.compare_providers --provider groq --limit 2
```

Then compare both providers on the same two notices:

```powershell
.\.venv\Scripts\python.exe -m eval.compare_providers --provider both --limit 2
```

Full ten-notice benchmark (allow several minutes for local OCR and Ollama):

```powershell
.\.venv\Scripts\python.exe -m eval.compare_providers --provider both --limit 10
```

Each provider runs separately, with no automatic fallback or response cache,
so the measured output is attributable to that provider. The original 20
fixture files are SHA-256 checked before any request; if they were changed
or regenerated, use the original project-bundled synthetic files. Never use
real notices or change their hashes to force remote evaluation. Output
contains only fixture names, counts, mismatched field names and latency,
not document content or extracted values. The 15-second default between
hosted requests helps with free-tier limits and is excluded from measured
inference latency. A failed call counts against accuracy. Engineering targets
produce nonzero exit when not met, even though a report is generated.

Reports:
- `eval/reports/phase11.1-provider-pilot.md` (subset).
- `eval/reports/phase11.1-provider-comparison.md` (ten fictional notices).
- Each row distinguishes raw model exact-match after token restoration from
  grounded extraction after deterministic checks. A grounded accuracy boost
  does not imply a better LLM. ZIP match measures jurisdiction lookup, not law.

Existing `eval.run_e2e --live-extraction` now measures the grounded extraction
path. Use the new comparison tool for raw-vs-grounded measurements.

## Actual hybrid workflow

```powershell
.\.venv\Scripts\python.exe -m eval.run_live_workflow --research-provider groq
```

Uses local Ollama extraction and local BGE/FAISS/BM25 indexes. The actual Groq
research call sees only public excerpts and public notice context. The
synthetic reviewer corrects grounded facts before confirmation. The report
`eval/reports/e2e-live-hybrid.md` distinguishes raw/grounded accuracy, ZIP
matching and human corrections. It requires AI excerpt selection for the
Groq research check rather than silently counting keyword fallback as
successful hosted inference. Run the old command without the flag for
local research. Both variants leave pending legal deadlines unavailable.

## Limits and release notes

Actual Groq POST, native schema acceptance, real provider comparisons and
the full LangGraph suite require the user's machine. No success report or
accuracy number is pre-populated. The original legal rule metadata and
public-source review status remain pending. This is legal information, not
legal advice or representation.

# Consolidated release candidate — local operation and readiness

This is one complete source distribution, not an incremental patch chain. It includes
all previous functionality through court-paper escalation, plus production hardening.
It is suitable for further validation and supervised testing, **not an independently
approved production legal deadline service**.

## Install or upgrade in PyCharm Community (Windows)

Keep a backup of your current repository. The archive can be extracted over your
project root, or into a fresh directory. It excludes `.env`, `.venv`, local private
sessions, existing public indexes and API keys. Never commit these local files.

Use the existing Python 3.11 interpreter at `.venv\Scripts\python.exe`. If starting
fresh, create it with `py -3.11 -m venv .venv`. From the project root:

```powershell
.\.venv\Scripts\python.exe tasks.py install
.\.venv\Scripts\python.exe scripts/check_env.py
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.build_knowledge --state all
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

On macOS/Linux, create the environment with `python3.11 -m venv .venv`; substitute
`.venv/bin/python` for every Windows interpreter invocation. Install Tesseract and
Poppler from your OS's package manager and set their executable/bin paths if needed.
The application binds to localhost, not the public internet.

Preserve your own secret keys and paths in `.env`. For your existing Ollama +
Groq + Tavily setup, update the following **without printing your keys**:

```dotenv
DEMO_MODE=false
LLM_PROVIDER=groq
LLM_MODEL=openai/gpt-oss-20b
GROQ_MODEL=openai/gpt-oss-20b
OLLAMA_MODEL=gemma3:1b-it-qat
OLLAMA_BASE_URL=http://localhost:11434
LLM_FALLBACKS=ollama
WEB_SEARCH_ENABLED=true
WEB_EXTRACT_ENABLED=true
LANGFUSE_ENABLED=false
```

Retain `GROQ_API_KEY`, `TAVILY_API_KEY`, `TESSERACT_CMD`, and `POPPLER_PATH`.
Choose a Groq model actually available to your account; the above matches the prior
configuration, not an assertion of future provider availability or free quota.
Private mode only uses Ollama, fast mode requires reviewing and approving masked
content before Groq submission, and manual mode needs no extraction model.
Real reviews require confirmation of extracted/entered facts. Public research may
use network calls. The review gate and printed-date arithmetic work independently
of model inference.

## One comprehensive audit command

```powershell
.\.venv\Scripts\python.exe -m scripts.release_audit --build --live
```

This attempts complete official-source builds of both states, validates index
integrity and freshness, checks legal rule metadata and referral directories, runs
environment/dependency checks, lint, typing, regression/coverage and offline E2E
scenarios, the configured provider smoke test, actual local and masked-hosted
extraction on ten immutable fictional documents, two real local-model source
workflows, Tavily CA/NY public searches, and a dependency vulnerability scan.
Allow time for downloads, OCR, local inference, and provider rate limits. It writes
`eval/reports/production-release-audit.md`. A nonzero exit is expected with currently
pending law review and external signoff. Test results are not legal approval.
If an official source cannot be fetched, diagnose the URL/network; an explicitly
`--allow-partial` build helps limited supervised testing, not a complete release gate.
Rebuild indexes after manifest changes or after 90 days. Indexes are public and
regenerable; no tenant data is used for building them.

## New storage and privacy behavior

Nothing is saved by default. Optional local snapshots use Scrypt and AES-256-GCM,
a unique salt and nonce, a user-selected passphrase, and a bounded envelope.
The new pinned runtime dependency is `cryptography`. The new developer dependency
`pip-audit` runs the vulnerability audit. Keep a secure backup of the passphrase:
lost passphrases are not recoverable. Reopen only in manual mode; old results,
draft approvals and legal-calculation applicability must be confirmed again.
Existing plaintext snapshots from old versions are NOT automatically encrypted or
deleted. Remove them separately after making an appropriate backup if necessary.
Exported PDF/DOCX files are not encrypted; delete them separately if needed.
Deletion is not guaranteed physical secure erasure.

Input sizes are restricted to 20 MB, 30 PDF pages, 16 MP per rendered page/image,
64 MP total OCR, and 40,000 extracted characters. A local OCR time budget prevents
unbounded scan work. Split long files or enter relevant details manually. The
private HTTP adapter does not follow redirects and bypasses environment proxies
for loopback requests. These controls reduce risk; they are not a security audit.

## Requirements before public production

- Qualified housing-law reviewer: approve actual operative CA/NY statutes, service,
  scope, explicit location/calendars, and validity dates. See
  [the official-source review dossier](production-legal-review.md). No reviewer
  identity or signature is fabricated. The bundled two rules are still blocked.
- Complete a fresh source build in the deployment environment and independently
  confirm the content and local scope. Citation presence alone does not prove
  legal entailment or applicability.
- Run the actual-provider pilot and evaluate a much larger representative
  anonymized dataset with qualified reference labels, including difficult scans,
  service variants, and locality exceptions. No model accuracy claim is made
  from the fake-model suite.
- Review dependency vulnerabilities, provider data handling, threat model,
  accessibility, resource exhaustion, error handling, monitoring, and recovery.
  Confirm the pinned Python 3.11 Windows setup and cross-platform support.
- Obtain independent legal, privacy and operational signoff. A scripted audit
  cannot replace this step. No court response deadline is computed by this
  pre-court notice engine.

Use real-notice mode with manual fact review, official-source excerpts, preparation
templates, and live contact information when a reviewed legal date is unavailable.
The honest release status is a production-oriented candidate with specific blockers.

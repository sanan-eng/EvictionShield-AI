# Phase 12.2 — Privacy-aware fast extraction

## Install

Apply this ZIP over the project root **after Phase 12.1**. Keep the existing
`.env`, virtual environment, source indexes and legal aid data. No new
dependencies are needed. Configure an existing Groq key and the working model:

```dotenv
DEMO_MODE=false
GROQ_MODEL=openai/gpt-oss-20b
GROQ_API_KEY=your_existing_key
```

Keep your existing Ollama settings. Private mode still uses the local Ollama
provider regardless of the primary gateway selection. Never commit the key.
The model above is an example using the model previously tested in this
project; select a model available in your Groq account.

From a Windows PowerShell terminal at the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_phase12_2_fast.py -v --tb=short
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.llm_smoke_test
.\.venv\Scripts\python.exe -m streamlit run app/main.py --server.fileWatcherType none
```

On macOS/Linux replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

## Exercise the workflow

1. Accept the legal-information disclaimer and choose **My notice · fast (Groq)**.
2. Paste or upload a synthetic notice. Choose **Prepare masked preview**.
3. Inspect the exact preview: names, addresses, personal identifiers and
   non-allowlisted words/numbers are masked locally. You can add exact phrases
   to mask further and rebuild the preview. No Groq request is made at this step.
4. Confirm the checkbox only if comfortable sending this masked context, then
   select **Send approved preview to Groq**.
5. Verify all extracted fields, including issue/service date, amount, notice type,
   jurisdiction and delivery method. Correct any missing or inaccurate fields
   before confirming.
6. Continue through the existing research, deadline, legal aid and draft review
   flow. Unreviewed legal rules must still refuse to produce a real deadline.
7. Repeat in private mode with the same synthetic notice for comparison.

Try changing the notice, model or additional mask phrases after preview. The
old approval cannot be used. Discarding the preview removes its in-memory
preparation data. If Groq is unavailable, choose private mode manually.

## Implementation and safety boundary

- Local text extraction and OCR; no original images or PDFs sent to Groq.
- Conservative allowlisted vocabulary with locally reversible opaque masks.
  Original numbers (dates, currency, ZIPs, etc.) are masked too.
- User-visible preview; approval binds the exact masked representation and model.
  The preview is passed with fixed extraction instructions and schema.
- The dedicated gateway is constrained to the approved Groq provider/model and
  exact masked notice. No automatic provider fallback or persistent response
  cache on that path.
- Local restoration and literal evidence validation recover explicitly labeled
  fields. Groq mainly classifies/structures the masked notice.
- Human fact confirmation and draft approval are unchanged; legal search still
  operates on public jurisdiction/topic data, and legal deadlines still use
  deterministic reviewed rules only.
- The regular private flow remains local for notice extraction; the offline demo
  remains synthetic.

## Limitations

Masking is not a guarantee of anonymization: retained generic words, layout,
context or inferences may be sensitive. Groq's processing and retention are
outside the app's control. Review every line, mask further or use private mode.
The original notice and restoration data exist temporarily in memory, not a
persistent application cache. Complex or unlabeled dates, amounts and parties
can remain unresolved and require manual confirmation. This phase does not
resolve the legal review TODO_VERIFY items, add court rules, or certify
production privacy. Tests use fake providers and synthetic notices. Live
Groq success, latency and extraction accuracy must be measured locally;
there is no new measured accuracy or speed claim.

EvictionShield AI: Architecture
Version 0.1 | Open-source, free-tier-first | Hackathon MVP: California and New York

EvictionShield AI provides legal information and navigation support. It is not legal
representation or a replacement for a qualified attorney.


1. Purpose and scope
EvictionShield AI helps tenants in the United States understand an eviction notice, find
the deadline that applies to them, learn their rights with cited sources, prepare a
response, and reach legal aid. The architecture supports all 50 states through data-driven
jurisdiction modules. The MVP implements California and New York.

In scope (MVP): notice upload (PDF, photo, or text), fact extraction, jurisdiction
resolution, deterministic deadline calculation, cited rights summary, action checklist,
editable letter drafts, legal aid directory.

Out of scope (MVP): court filing, e-filing integrations, legal representation, outcome
prediction, user accounts.


2. Design principles
 1. LLMs extract and explain; code decides. Deadlines, notice-type rules, and
    jurisdiction logic live in deterministic Python and YAML, never in prompts.
 2. Curated corpus first, live search second. The product must not depend on a
    website's uptime or layout.
 3. Every legal claim carries a source: URL, section reference, and effective or retrieved
    date.
 4. Uncertainty stops the pipeline. Low confidence on notice type, dates, or jurisdiction
    triggers a question to the user, not a guess.
 5. Jurisdictions are data, not code. Adding a state means adding a rules folder, a corpus
    folder, and a legal aid file.
 6. Privacy by default. Nothing is stored unless the user opts in. PII is redacted before
    text reaches a hosted LLM.
 7. Human in the loop. The user confirms extracted facts before calculation and approves
    drafts before export.




                                                                                       Page 1 of 11
3. System overview
 +---------------------------- Streamlit UI -----------------------------+
 | Upload > Confirm facts > Deadline banner > Rights > Drafts > Legal aid |
 +-----------------------------------+----------------------------------+
                                     | direct Python call
 +-----------------------------------v----------------------------------+
 |                    LangGraph Orchestrator (CaseState)                  |
 |                                                                                      |
 | [Document] > [Jurisdiction] > (confirm facts: user interrupt)                        |
 |                                      |                                               |
 |                    +-----------------+------------------+                            |
 |                    v                                    v                            |
 |              [Legal Research]                         [Deadline and Planner]         |
 |                     |                                             |                  |
 |                    +----------------+-------------------+                            |
 |                                     v                                                |
 |                            [Defense Drafting]                                        |
 |                                     v                                                |
 |                          (review gate: user interrupt)                               |
 |                                            v                                         |
 |                            [Legal Aid]                                 |
 +--------+------------------+------------------+-----------------------+
            |                       |                        |
     +------v-------+    +-------v--------+        +------v--------+
     | LLM Gateway |     | Knowledge Layer|        | Rules Engine |
     +--------------+    +----------------+        +---------------+
            |                  |                  |
         SQLite (LLM cache, corpus metadata, eval results, optional sessions)


The UI calls the graph directly in-process. A FastAPI layer is optional and can be added
later for a public API or alternative frontend.


4. Agents
Each agent is a LangGraph node with typed input and output so it can be tested alone.


 Agent             Responsibility                 LLM?                  Output

 Document          Text extraction                Yes                   NoticeFacts with per-
                   (PyMuPDF, then                                       field confidence
                   Tesseract fallback, or a
                   vision model for photos)
                   and field extraction




                                                                                        Page 2 of 11
 Agent            Responsibility              LLM?                   Output

 Jurisdiction     Resolve state, county,      Rarely (ZIP table      Jurisdiction
                  city from address or ZIP;   first)
                  flag local ordinances

 Legal            Hybrid retrieval filtered   Yes                    Citations,
 Research         by state and notice type;                          RightsSummary
                  cited summary

 Deadline and     Call the rules engine;      No for dates; yes      DeadlineResult,
 Planner          compute urgency; build      only for plain-        ActionPlan
                  checklist                   language wording

 Defense          Letters, evidence           Yes                    Drafts with
 Drafting         checklist, response                                mandatory review
                  outline                                            flag

 Legal Aid        Match jurisdiction and      No (curated            AidResource list
                  urgency to organizations    directory)
                  and hotlines



Routing rules (conditional edges)
    Any critical field below 0.8 confidence routes to the user confirmation step.
    Unknown notice type routes to ask-the-user, then legal aid referral. It never routes to
    drafting.
    A deadline within 3 days sets the urgent flag and moves legal aid contacts to the top
    of the output.
    A court summons or petition routes to an escalation view that recommends
    contacting legal aid immediately.
    Jurisdiction with no rules module returns a clear unsupported-state message with
    general resources.


5. Shared state and data models
All models are Pydantic v2.

 class NoticeFacts(BaseModel):
      notice_type: Literal["pay_or_quit", "cure_or_quit",
 "no_fault_termination",
                           "rent_demand", "petition_summons", "unknown"]
      issue_date: date | None
      service_date: date | None



                                                                                        Page 3 of 11
    delivery_method: Literal["personal", "substituted", "post_and_mail",
"mail", "unknown"]
    amount_claimed: Decimal | None
    landlord_name: str | None
    tenant_name: str | None
    property_address: str | None
    stated_reason: str | None
    confidence: dict[str, float]


class Jurisdiction(BaseModel):
    state: str
    county: str | None
    city: str | None
    local_rules_flags: list[str]     # e.g. rent_control_city
    confidence: float


class DeadlineResult(BaseModel):
    response_deadline: date
    calculation_steps: list[str]     # human-readable audit trail
    rule_id: str
    source_url: str
    rule_effective_date: date
    assumptions: list[str]
    verify_warning: str
    urgent: bool


class Citation(BaseModel):
    chunk_id: str
    source_url: str
    section: str | None
    authority_level: Literal["statute", "court", "legal_aid",
"live_unverified"]
    effective_or_retrieved_date: date


class CaseState(BaseModel):
    raw_input: RawInput
    facts: NoticeFacts | None
    facts_confirmed: bool = False
    jurisdiction: Jurisdiction | None
    deadline: DeadlineResult | None
    rights: RightsSummary | None
    action_plan: ActionPlan | None
    drafts: list[Draft] = []




                                                                           Page 4 of 11
      aid: list[AidResource] = []
      flags: list[str] = []                 # urgent, unsupported_state,
 low_confidence
      audit_log: list[AuditEvent] = []


The calculation_steps field drives the UI explanation, for example: "Served Mon Dec 7.
Counting excludes weekends and judicial holidays. Day 3 is Thu Dec 10."


6. Rules engine (deterministic)
Rules are YAML files, one per notice type per state, validated by Pydantic at load time.

 # rules/ca/pay_or_quit.yaml
 rule_id: ca_pay_or_quit
 state: CA
 notice_type: pay_or_quit
 period_days: 3
 day_count: court_days
 start_counting: day_after_service
 delivery_adjustments:
    personal: { add_days: 0 }
    post_and_mail: { add_days: 5 }
 holiday_calendar: ca_judicial
 source_url: "TO BE FILLED FROM OFFICIAL SOURCE"
 effective_date: "TO BE FILLED"
 reviewed_by: null
 reviewed_on: null


Engine contract: engine.compute(facts, jurisdiction) -> DeadlineResult .

    Uses python-dateutil and the holidays package, with overrides for state judicial
    holidays.
    Handles day counting modes (calendar days, court days, business days), weekend and
    holiday rollover, and delivery-method adjustments.
    Records every assumption (for example, delivery method assumed personal) and
    lowers certainty in the warning text.
    Refuses to compute when required facts are missing and returns the exact questions
    to ask the user.

Legal accuracy note: the day counts, mail extensions, and recent statutory changes in
these files must be verified against official sources and, ideally, reviewed by a legal aid
professional before any public demo. The reviewed_by and reviewed_on fields are
surfaced in the UI so users see how recently a rule was checked.




                                                                                        Page 5 of 11
Testing: at least five unit tests per rule, including weekend, holiday, month-end, year-end,
and delivery-method edge cases.


7. Knowledge layer (RAG)

Ingestion (offline scripts, committed to the repo)
 1. Fetch from curated sources listed in per-state manifests: state statutes, court self-
    help pages, official legal aid guides, and local tenant resources.
 2. Parse HTML and PDF to text.
 3. Chunk by legal structure (section-aware, about 300 to 500 tokens, with overlap).
 4. Attach metadata to every chunk: state, county, city, topic, notice types, source URL,
    retrieved date, effective date, authority level.
 5. Embed with BAAI/bge-small-en-v1.5 (local, CPU-friendly) into FAISS. Build a BM25
    index over the same chunks.


Query time
 1. Metadata pre-filter by state and notice type.
 2. Retrieve top-k from FAISS and BM25, merge with reciprocal rank fusion.
 3. Optional cross-encoder rerank if latency allows.
 4. Generate an answer constrained to the retrieved chunks. Every sentence must cite a
    chunk ID. A validator drops uncited sentences.
 5. Live search fallback triggers only when top scores fall below a threshold. Restricted
    to an allowlist of domains (.gov, court domains, recognized legal aid sites). Results are
    labeled "live source, not verified."


Refresh
A scheduled GitHub Actions job re-fetches sources, diffs them, and opens a pull request
when content changes. Maintainers review before the index is rebuilt.


8. LLM gateway
One abstraction, llm.complete(task, schema, **opts) , with pluggable providers so
agents never import a vendor SDK.




                                                                                       Page 6 of 11
 Task                           Primary (free tier)                Fallback

 Field extraction               Llama 3.3 70B on Groq, or          Local Qwen2.5-7B via
                                Gemini Flash                       Ollama

 Photo notices                  Gemini Flash (vision)              Tesseract, then a text
                                                                   model

 Research summary and           Llama 3.3 70B or Gemini Flash      OpenRouter free models
 drafting

 Embeddings                     Local bge-small                    None needed


Practices:

    Structured output validated with Pydantic, with automatic retry and repair.
    Temperature 0 for extraction.
    SQLite response cache keyed by prompt hash, which saves rate limits and makes
    demos repeatable.
    Provider selection by environment variable. Free-tier limits and model names change
    often, so verify before each release and keep the Ollama path working.


9. Safety and guardrails
    Disclaimers at the start and beside every deadline and draft.
    PII redaction (names, addresses, phone numbers) before hosted-LLM calls, with local
    re-insertion into drafts.
    No fabricated law. Citation validator, and "I could not find this" is an allowed answer.
    Drafting limits: letters, checklists, and response outlines only. Anything resembling a
    court filing carries a review banner and a recommendation to consult an attorney.
    Escalation: urgent deadlines, summons or petitions, and unknown notice types put
    legal aid contacts first.
    Prompt injection defense: notice text and web results are untrusted data and are
    never treated as instructions. Extraction prompts use delimiters and strict schemas.
    Human gates: LangGraph interrupts for fact confirmation and draft approval.
    Honest uncertainty: the UI shows confidence and assumptions, never a bare date.



10. Evaluation and observability
Eval set: 15 to 20 synthetic notices (clean PDF, phone photo, scanned, messy layout) with
ground-truth fields and deadlines in eval/ . Never use real tenant documents.


                                                                                       Page 7 of 11
Metrics:

      Field extraction accuracy
      Notice-type classification accuracy
      Deadline exact-match rate
      Citation validity (does the cited chunk support the claim)
      Correct refusal or clarification rate on ambiguous inputs
      End-to-end latency

Evals run in GitHub Actions on every pull request and publish a README badge.

Tracing: Langfuse (self-hostable, free cloud tier) or LangSmith free tier, capturing each
node's input, output, latency, and token use.


11. Privacy and security
      No persistence by default. Session data lives in memory and is cleared on exit.
      Opt-in storage encrypts data at rest and offers one-click deletion.
      API keys come from environment variables and are never committed.
      Logs and traces redact PII.
      Dependencies are pinned and scanned (Dependabot, pip-audit).
      Prompt cache entries never contain unredacted PII.


12. Technology stack (free and open source)

 Layer                       Tool

 UI                          Streamlit

 Orchestration               LangGraph (pinned version)

 LLMs                        Groq and Gemini free tiers, Ollama locally,
                             OpenRouter free models

 Embeddings and rerank       sentence-transformers

 Search                      FAISS, rank_bm25

 Documents                   PyMuPDF, pytesseract, pdf2image

 Validation                  Pydantic v2

 Dates                       python-dateutil, holidays




                                                                                        Page 8 of 11
 Layer                   Tool

 Storage                 SQLite

 Web fallback            duckduckgo-search or Tavily free tier

 Exports                 python-docx, reportlab

 CI and refresh          GitHub Actions

 Hosting                 Hugging Face Spaces or Streamlit Community
                         Cloud

 Tracing                 Langfuse


Hugging Face free CPU tiers have limited memory. Keep the index small and the
embedding model light.


13. Repository structure
 evictionshield/
   app/                         Streamlit UI
   core/
     graph.py                   LangGraph definition
     state.py                   Pydantic models
     llm/                       gateway, providers, cache
     agents/                    document, jurisdiction, research, planner,
 drafting, aid
     safety/                    redaction, citation validator, injection guards
   rules/
     ca/*.yaml
     ny/*.yaml
     engine.py
   knowledge/
     sources/{ca,ny}/           source manifests
     ingest/                    fetch, parse, chunk, embed
     index/                     FAISS and BM25 artifacts
     retrieve.py
   data/legal_aid/{ca,ny}.yaml
   eval/                        synthetic notices, ground truth, runner
   tests/
   docs/                        architecture, add-a-state guide, disclaimers
   .github/workflows/           tests, eval, corpus refresh




                                                                                Page 9 of 11
14. Extending to a new state
 1. Add rules/<state>/*.yaml and tests.
 2. Add knowledge/sources/<state>/manifest.yaml and run ingestion.
 3. Add data/legal_aid/<state>.yaml .
 4. Add ZIP and county mappings if missing.
 5. Add eval notices with ground truth.
 6. Get legal review and fill reviewed_by .

No agent code should change. If it does, the abstraction needs fixing.


15. Deployment
    Local: pip install , run Streamlit, optional Ollama for fully offline use.
    Demo: Hugging Face Space or Streamlit Community Cloud with keys stored as
    secrets.
    Containerization: a Dockerfile for reproducible runs.


16. Risks and mitigations

 Risk                                     Mitigation

 Wrong deadline                           Deterministic engine, tests, assumptions shown,
                                          verify warning, legal review

 Hallucinated law                         Citation-constrained generation, validator, allowed
                                          refusal

 Free-tier rate limits                    Caching, provider fallback, local Ollama path

 Poor OCR on photos                       Vision model first, confidence gating, user
                                          confirmation

 Outdated sources                         Scheduled refresh, retrieved and effective dates
                                          on every citation

 Unauthorized practice of law             Information-only framing, no representation,
 concerns                                 review gates, legal aid referral

 Scope overrun                            Vertical slice first, then widen




                                                                                          Page 10 of 11
17. Build order
 1. Contracts: Pydantic models and a LangGraph skeleton with stub agents running end
   to end.
 2. Rules engine and tests for California, then New York.
 3. LLM gateway and Document agent against sample notices.
 4. Ingestion and retrieval with citations.
 5. Planner, drafting, and legal aid directory.
 6. UI: confirmation step, deadline banner, export.
 7. Eval run, guardrail tests, README, demo script.


18. Open decisions
   Primary LLM provider, based on current free-tier limits and hackathon rules.
   Who performs legal review of the rules files.
   Whether pre-event commits are allowed by the hackathon.
   Whether to include NY in the first release or add it after California passes evals.




                                                                                     Page 11 of 11


Architecture addendum — December 13, 2026

User-authorized two-tier rule information: DeadlineResult.source_count contains a
conditional ordinary counting outcome with source/date/assumption evidence.
It is not response_deadline, which remains gated by independently reviewed rules
and explicit case applicability. The Planner uses the locally curated research
YAML and shared deterministic arithmetic if the independent rule is unverified.
Uncertain facts, calendar/scope mismatches and conflicting notice details stop
the conditional outcome. No LLM or live public search can approve rules or
calculate dates. See docs/official-source-counting.md.

Statewide and review-integrity addendum — December 13, 2026

`rules/coverage/{state}.yaml` provides public county names and a typed inventory
of recognized notice categories. The conditional source-count layer uses this
inventory, not a short city allowlist, for the ordinary statewide baseline;
reported city/county is not a local-law validation. Information-only and court
topics cannot borrow another counting method. A reviewed production rule must
pass both original metadata and detached Ed25519 attestation checks against the
separately controlled public reviewer registry. App results are revalidated before
redisplay. All private signing keys are external. See
docs/statewide-coverage-independent-review.md.

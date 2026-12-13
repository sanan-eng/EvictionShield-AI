# Phase 11 — real local workflow

Two fictional PDFs; actual local Ollama extraction. Research: groq. No Tavily. Groq, if selected, receives public research content only.
Synthetic reviewer corrects grounded facts against ground truth before confirmation.
Workflow success after correction is not raw model accuracy or legal approval.

| State | Workflow | Raw matches | Grounded matches | ZIP raw / grounded | Human corrections | Seconds |
|---|---|---:|---:|---|---:|---:|
| CA | PASS | 8/9 | 9/9 | no / yes | 0 | 59.48 |
| NY | PASS | 7/9 | 9/9 | yes / yes | 0 | 56.45 |

## Workflow checks

- CA fact_confirmation_gate: PASS
- CA no_unreviewed_deadline: PASS
- CA local_source_citations: PASS
- CA source_excerpt_selected: PASS
- CA groq_research_selected: PASS
- CA aid_before_drafts: PASS
- CA approval_gate: PASS
- CA approved_drafts: PASS
- CA export_review_warning: PASS
- NY fact_confirmation_gate: PASS
- NY no_unreviewed_deadline: PASS
- NY local_source_citations: PASS
- NY source_excerpt_selected: PASS
- NY groq_research_selected: PASS
- NY aid_before_drafts: PASS
- NY approval_gate: PASS
- NY approved_drafts: PASS
- NY export_review_warning: PASS

Source metadata and excerpt presence checked; legal applicability unmeasured.

# Phase 11 — real local workflow

Two fictional PDFs; actual Ollama and local corpus. No Tavily or hosted fallback.
Synthetic reviewer corrects extracted facts against ground truth before confirmation.
Workflow success after correction is not raw model accuracy or legal approval.

| State | Workflow | Raw field matches | ZIP match | Corrected fields | Seconds |
|---|---|---:|---|---:|---:|
| CA | PASS | 6/9 | no | 3 | 74.91 |
| NY | PASS | 6/9 | no | 3 | 64.23 |

## Workflow checks

- CA fact_confirmation_gate: PASS
- CA no_unreviewed_deadline: PASS
- CA local_source_citations: PASS
- CA source_excerpt_selected: PASS
- CA aid_before_drafts: PASS
- CA approval_gate: PASS
- CA approved_drafts: PASS
- CA export_review_warning: PASS
- NY fact_confirmation_gate: PASS
- NY no_unreviewed_deadline: PASS
- NY local_source_citations: PASS
- NY source_excerpt_selected: PASS
- NY aid_before_drafts: PASS
- NY approval_gate: PASS
- NY approved_drafts: PASS
- NY export_review_warning: PASS

Source metadata and excerpt presence checked; legal applicability unmeasured.

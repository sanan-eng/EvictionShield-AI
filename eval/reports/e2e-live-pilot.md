# Phase 11 — live local extraction

Synthetic documents only. Actual local inference; no hosted fallback.
Pilot subset; not a complete dataset evaluation.

| Field | Exact match | Target | Status |
|---|---:|---:|---|
| notice_type | 2/2 (100.0%) | 95% | PASS |
| issue_date | 2/2 (100.0%) | 95% | PASS |
| service_date | 2/2 (100.0%) | 95% | PASS |
| delivery_method | 2/2 (100.0%) | 90% | PASS |
| tenant_name | 2/2 (100.0%) | 90% | PASS |
| landlord_name | 2/2 (100.0%) | 90% | PASS |
| property_address | 2/2 (100.0%) | 90% | PASS |
| amount_claimed | 2/2 (100.0%) | 95% | PASS |
| stated_reason | 2/2 (100.0%) | 85% | PASS |

- Overall exact match: 18/18 (100.0%); target 90%
- Failed documents: 0/2
- All targets met: yes
- Mean latency: 54.99 s
- Median latency: 54.99 s
- P95 latency: 58.78 s

Exact match is for typed field values; this is not a legal accuracy estimate.

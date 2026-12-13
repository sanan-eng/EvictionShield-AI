# Phase 11.1 — provider comparison

2/10 original fictional notices per provider.
One response per notice, no provider fallback or persistent cache.
Grounded scores include deterministic corrections from the same notice text; they do not measure raw model quality.

| Provider | Model | Raw exact match | Grounded exact match | Location raw / grounded | Failed calls | Mean seconds |
|---|---|---:|---:|---:|---:|---:|
| ollama | gemma3:1b-it-qat | 16/18 (88.9%) | 18/18 (100.0%) | 2/2 / 2/2 | 0/2 | 56.12 |
| groq | openai/gpt-oss-20b | 18/18 (100.0%) | 18/18 (100.0%) | 2/2 / 2/2 | 0/2 | 1.78 |

## ollama / gemma3:1b-it-qat

| Field | Raw | Grounded | Target | Grounded status |
|---|---:|---:|---:|---|
| notice_type | 2/2 | 2/2 | 95% | PASS |
| issue_date | 2/2 | 2/2 | 95% | PASS |
| service_date | 2/2 | 2/2 | 95% | PASS |
| delivery_method | 2/2 | 2/2 | 90% | PASS |
| tenant_name | 1/2 | 2/2 | 90% | PASS |
| landlord_name | 1/2 | 2/2 | 90% | PASS |
| property_address | 2/2 | 2/2 | 90% | PASS |
| amount_claimed | 2/2 | 2/2 | 95% | PASS |
| stated_reason | 2/2 | 2/2 | 85% | PASS |

| Fixture | Raw mismatches (fields) | Grounded mismatches (fields) | Seconds |
|---|---|---|---:|
| notice_00 | none | none | 61.02 |
| notice_01 | tenant_name, landlord_name | none | 51.22 |

## groq / openai/gpt-oss-20b

| Field | Raw | Grounded | Target | Grounded status |
|---|---:|---:|---:|---|
| notice_type | 2/2 | 2/2 | 95% | PASS |
| issue_date | 2/2 | 2/2 | 95% | PASS |
| service_date | 2/2 | 2/2 | 95% | PASS |
| delivery_method | 2/2 | 2/2 | 90% | PASS |
| tenant_name | 2/2 | 2/2 | 90% | PASS |
| landlord_name | 2/2 | 2/2 | 90% | PASS |
| property_address | 2/2 | 2/2 | 90% | PASS |
| amount_claimed | 2/2 | 2/2 | 95% | PASS |
| stated_reason | 2/2 | 2/2 | 85% | PASS |

| Fixture | Raw mismatches (fields) | Grounded mismatches (fields) | Seconds |
|---|---|---|---:|
| notice_00 | none | none | 1.95 |
| notice_01 | none | none | 1.61 |

Location matching checks state/county/city resolved from ZIP, not legal coverage.
Targets are engineering targets, not legal accuracy. A pilot is not the full benchmark.
Latencies include local PDF/OCR and response validation, but exclude inter-request pauses.

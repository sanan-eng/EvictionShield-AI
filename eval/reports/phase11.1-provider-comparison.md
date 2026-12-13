# Phase 11.1 — provider comparison

10/10 original fictional notices per provider.
One response per notice, no provider fallback or persistent cache.
Grounded scores include deterministic corrections from the same notice text; they do not measure raw model quality.

| Provider | Model | Raw exact match | Grounded exact match | Location raw / grounded | Failed calls | Mean seconds |
|---|---|---:|---:|---:|---:|---:|
| ollama | gemma3:1b-it-qat | 85/90 (94.4%) | 90/90 (100.0%) | 10/10 / 10/10 | 0/10 | 53.47 |
| groq | openai/gpt-oss-20b | 90/90 (100.0%) | 90/90 (100.0%) | 10/10 / 10/10 | 0/10 | 2.55 |

## ollama / gemma3:1b-it-qat

| Field | Raw | Grounded | Target | Grounded status |
|---|---:|---:|---:|---|
| notice_type | 10/10 | 10/10 | 95% | PASS |
| issue_date | 10/10 | 10/10 | 95% | PASS |
| service_date | 10/10 | 10/10 | 95% | PASS |
| delivery_method | 10/10 | 10/10 | 90% | PASS |
| tenant_name | 6/10 | 10/10 | 90% | PASS |
| landlord_name | 9/10 | 10/10 | 90% | PASS |
| property_address | 10/10 | 10/10 | 90% | PASS |
| amount_claimed | 10/10 | 10/10 | 95% | PASS |
| stated_reason | 10/10 | 10/10 | 85% | PASS |

| Fixture | Raw mismatches (fields) | Grounded mismatches (fields) | Seconds |
|---|---|---|---:|
| notice_00 | none | none | 51.47 |
| notice_01 | none | none | 52.32 |
| notice_02 | none | none | 50.14 |
| notice_03 | none | none | 51.19 |
| notice_04 | none | none | 55.13 |
| notice_05 | tenant_name | none | 53.74 |
| notice_06 | tenant_name | none | 54.94 |
| notice_07 | tenant_name | none | 54.23 |
| notice_08 | none | none | 57.02 |
| notice_09 | tenant_name, landlord_name | none | 54.56 |

## groq / openai/gpt-oss-20b

| Field | Raw | Grounded | Target | Grounded status |
|---|---:|---:|---:|---|
| notice_type | 10/10 | 10/10 | 95% | PASS |
| issue_date | 10/10 | 10/10 | 95% | PASS |
| service_date | 10/10 | 10/10 | 95% | PASS |
| delivery_method | 10/10 | 10/10 | 90% | PASS |
| tenant_name | 10/10 | 10/10 | 90% | PASS |
| landlord_name | 10/10 | 10/10 | 90% | PASS |
| property_address | 10/10 | 10/10 | 90% | PASS |
| amount_claimed | 10/10 | 10/10 | 95% | PASS |
| stated_reason | 10/10 | 10/10 | 85% | PASS |

| Fixture | Raw mismatches (fields) | Grounded mismatches (fields) | Seconds |
|---|---|---|---:|
| notice_00 | none | none | 3.02 |
| notice_01 | none | none | 1.51 |
| notice_02 | none | none | 1.34 |
| notice_03 | none | none | 1.68 |
| notice_04 | none | none | 2.78 |
| notice_05 | none | none | 2.75 |
| notice_06 | none | none | 3.44 |
| notice_07 | none | none | 3.13 |
| notice_08 | none | none | 3.20 |
| notice_09 | none | none | 2.67 |

Location matching checks state/county/city resolved from ZIP, not legal coverage.
Targets are engineering targets, not legal accuracy. A pilot is not the full benchmark.
Latencies include local PDF/OCR and response validation, but exclude inter-request pauses.

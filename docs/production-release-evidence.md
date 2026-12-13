# Consolidated release evidence — December 13, 2026

The complete repository was assembled and tested in the available isolated
Python 3.12.16 environment, with compatible installed dependencies. Python 3.11
is the required deployment interpreter, and the code and Ruff target remain 3.11.
This is not a successful Python 3.11 Windows validation or independent safety
certification. No tenant records or API credentials were used.

| Check | Observed result |
|---|---|
| Full regression suite | 484 passed, 1 LangGraph deprecation warning, 21.86 seconds |
| New production hardening tests | 12 passed (included above) |
| End-to-end workflow evaluation | 14/14 passed; 1.676 seconds; fictional fixtures and fake/injected providers |
| Ruff lint | All checks passed |
| Ruff formatting | 133 Python files already formatted |
| CA and NY manifests | Both validate; 5 enabled official sources each |
| CA and NY legal aid | 6 current source-checked entries in each directory; US fallback 1 |
| Heuristic secret/private-path scan | 0 potential issues; Git tracking not available |
| PII transport/log checks | Regression tests passed with synthetic fixtures |
| Strict deadline rules review | 0 metadata-ready, 2 blocked, 0 invalid |
| Fresh full actual-source indexes | Not built here; missing in distribution |
| Live Groq/Ollama/Tavily, extraction accuracy and real workflow | Not run here; local keys, model, and corpus required |
| Mypy / coverage / dependency vulnerability scan | Not run; tools unavailable and installation could not resolve packages here |
| Independent legal, privacy, security and operational signoff | Not obtained |

Existing regression tests used fake models or network mocks. The current offline E2E
report is in `eval/reports/e2e-offline.md`. The actual source/legal rule artifact
audit is in `eval/reports/production-release-audit.md`. Earlier pilot results are
not a measurement of the consolidated release. Run the complete audit on the
deployment laptop as described in the guide; provide representative labeled cases
and qualified rule approval before public use.

## Changes in this source distribution

- Encrypted opt-in snapshots with authenticated encryption and new-review imports.
- A manual no-model fact-review route, including literal evidence extraction and
  the same confirmation and escalation gates.
- Notice resource limits and no-redirect loopback/HTTPS transport.
- Explicit answers required for reviewed rule applicability; unreviewed legal
  candidate values remain unavailable to the deadline engine.
- Expanded official court-paper sources and verified geographic source scope,
  corpus freshness, integrity and coverage validation.
- One release audit and actual local/hosted-masked extraction pilot command.
  The pilot uses the prior per-field targets plus a stricter chosen 95% overall
  threshold; that is an engineering acceptance target, not a measured result.
- Consistent lint/format, CPU install and version diagnosis.

The code remains limited to the approved application architecture. External
source recency and scope checks do not certify legal correctness. The production
release audit intentionally cannot grant independent signoff.

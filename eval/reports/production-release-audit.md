# EvictionShield production release evidence

Automated checks describe measured readiness, not professional certification.

| Gate | Status | Detail |
|---|---|---|
| CA legal rule review | BLOCKED | TODO_VERIFY remains; Qualified reviewer identity and review date missing; Explicit reviewed holiday calendar required; Source sections, calendar provenance, location and coverage review missing; Reviewed fingerprint missing |
| CA source manifest | PASS | 5 enabled sources. |
| CA local corpus | BLOCKED | Unavailable, stale or invalid (FileNotFoundError); rebuild. |
| NY legal rule review | BLOCKED | TODO_VERIFY remains; Qualified reviewer identity and review date missing; Explicit reviewed holiday calendar required; Source sections, calendar provenance, location and coverage review missing; Reviewed fingerprint missing |
| NY source manifest | PASS | 5 enabled sources. |
| NY local corpus | BLOCKED | Unavailable, stale or invalid (FileNotFoundError); rebuild. |
| CA legal-aid directory | PASS | 6 current source-checked entries. |
| NY legal-aid directory | PASS | 6 current source-checked entries. |
| US legal-aid directory | PASS | 1 current source-checked entries. |
| Heuristic secrets/private-path scan | PASS | 0 potential issue(s); not a comprehensive audit. |
| Python runtime | BLOCKED | Actual runtime 3.12.16; release requires 3.11. |
| Engineering runtime checks | BLOCKED | Not run in artifact-only mode. |
| Live provider/extraction/security checks | BLOCKED | Run with --live. |
| Independent legal, privacy and operational signoff | BLOCKED | External qualified reviewers and representative evaluation are required. |

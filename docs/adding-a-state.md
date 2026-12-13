# Adding a state

1. Create `rules/<state>/` with one YAML file per supported notice type. Copy the schema shape from CA, not its legal values. Leave unknown values `TODO_VERIFY`.
2. Have a qualified local legal reviewer verify service, counting, holidays, local overrides, effective dates and source URLs. Record reviewer and date only after review.
3. Add `knowledge/sources/<state>/manifest.yaml` with official HTTPS sources, authority levels and notice-type tags. Run `python -m knowledge.ingest.build knowledge/sources/<state>/manifest.yaml knowledge/index/<state>`.
4. Extend `data/jurisdictions/zip.csv` with verified geographic mappings and retain ambiguity flags. ZIP alone is not proof of legal jurisdiction.
5. Add `data/legal_aid/<state>.yaml` using the directory schema. Verify coverage, contact URL and review date.
6. Add synthetic fixtures and independently calculated expected dates, including holidays, delivery methods and missing facts. Run tests, eval and manual confirmation/approval routing checks. Do not enable real use until review is complete.

For production deadlines, use the bounded review metadata, reviewed local calendar
and content fingerprint described in [deadline-rule-candidates.md](deadline-rule-candidates.md).
Never activate a rule merely because a source was retrieved. The rule engine currently
restricts automatic real-case calculations to personally delivered pre-court notices
whose period, local scope and applicability have been confirmed.

For Phase 10.6 directory data, see [legal-aid-directory.md](legal-aid-directory.md).
Use checked official intake URLs, geographic filters, explicit HTTPS domain
allowlists and source-check dates; legal aid listings are separate from legal rule
approval. Do not guess provider eligibility or mark incomplete contacts source-checked.

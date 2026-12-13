# Phase 12.1: Rich-text notice extraction fix

The Phase 11.1 label validator accepted plain labels but discarded values copied
with Markdown emphasis around labels, for example `**Service Date:**`.
Personal delivery was also rejected because the enum normalizer accepted only
`personal`.

The fix recognizes explicit plain and formatted labels, paired emphasis,
nonbreaking spaces, common USD prefixes and explicit delivery aliases. Repeated
typed labels may agree, but conflicts are still rejected. The redaction map uses
the same explicit name/address label reader. The model and retrieval architecture,
private local-only routing, human confirmation, and legal deadline rules have not
changed. Unlabeled prose, requested payment dates, table totals, ambiguous dates,
other currencies, and conflicting values cannot become guessed facts.

No new dependencies. Stop Streamlit, extract this patch at the project root and run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_rich_notice_extraction.py -q
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app/main.py --server.fileWatcherType none
```

The optional watcher flag disables Streamlit's file-change inspection; restart
manually after editing files. It does not change Torch inference.

The regression fixture reproduces the detailed pasted notice. Expected issue
date 2026-12-10, service date 2026-12-11, claimed amount 3000.00 USD, and personal
delivery. The requested payment date 2026-12-17 must not be used as a verified
legal deadline. The actual notice type still depends on classification and user review.

Author checks: 23 new deterministic tests; 44 including previous hybrid tests;
full suite 306 passed on scratch Python 3.12 with pinned Streamlit/LangGraph;
for the full-suite run the stale scratch graph test was temporarily aligned with
the developer's earlier Windows dict.get deadline fix, then restored. No actual
model call or Windows run was conducted. Ruff passed on the changed Python files.

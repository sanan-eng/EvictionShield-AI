"""Test the evaluation harness itself with fictional cases and temporary artifacts."""

import importlib.util
import os
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from core.agents.research import research
from core.llm.gateway import Gateway
from core.llm.providers.fake import FakeProvider
from core.state import CaseState, Jurisdiction, RawInput
from eval.e2e_cases import FixtureSearch, fixture_facts, fixture_source, scenarios
from eval.run_e2e import (
    OFFLINE_ENV,
    ExtractionMetrics,
    ScenarioResult,
    _fixture_extraction,
    _location,
    offline_report,
    run_scenario,
)
from eval.run_live_workflow import citations_match
from scripts.hackathon_check import aid_checks, corpus_checks, rule_checks
from scripts.security_check import scan

ROOT = Path(__file__).resolve().parents[1]


class EvaluationTests(unittest.TestCase):
    def test_fixture_identifiers_are_unique(self) -> None:
        cases = scenarios()
        self.assertEqual(len(cases), 14)
        self.assertEqual(len({s.name for s in cases}), 14)

    def test_fixture_transport_and_location(self) -> None:
        with patch.dict(os.environ, OFFLINE_ENV):
            for scenario in scenarios():
                with self.subTest(case=scenario.name):
                    facts, ok = _fixture_extraction(scenario)
                    self.assertTrue(ok)
                    self.assertEqual(_location(facts, scenario).state, scenario.state)

    def test_source_grounding_rejects_invalid_selector(self) -> None:
        for scenario in scenarios()[:4]:
            with self.subTest(case=scenario.name), patch.dict(os.environ, OFFLINE_ENV):
                source = fixture_source(scenario)
                state = CaseState(
                    raw_input=RawInput(),
                    facts_confirmed=True,
                    facts=fixture_facts(scenario),
                    jurisdiction=Jurisdiction(state=scenario.state, confidence=1),
                )
                result = research(
                    state,
                    FixtureSearch(source),
                    Gateway(
                        [
                            FakeProvider(['{"selected_ids":["E1","INVALID"]}']),
                        ]
                    ),
                )["rights"]
                self.assertEqual(result.removed_claims, 1)
                self.assertEqual(len(result.citations), 1)
                self.assertIn(source.text, result.summary)
                self.assertIn("LEGAL REVIEW PENDING", result.summary)

    def test_live_citation_provenance_checks(self) -> None:
        scenario = scenarios()[0]
        source = fixture_source(scenario)
        case = CaseState(
            raw_input=RawInput(),
            facts_confirmed=True,
            facts=fixture_facts(scenario),
            jurisdiction=Jurisdiction(state=scenario.state, confidence=1),
        )
        case.rights = research(case, FixtureSearch(source))["rights"]
        self.assertTrue(citations_match(case, [source]))
        self.assertFalse(citations_match(case, []))
        self.assertFalse(citations_match(case, [source.model_copy(update={"state": "NY"})]))
        case.rights.citations[0].source_url = "https://example.invalid/not-retrieved"
        self.assertFalse(citations_match(case, [source]))

    def test_wrong_state_source_is_refused(self) -> None:
        scenario = next(s for s in scenarios() if s.wrong_source)
        state = CaseState(
            raw_input=RawInput(),
            facts_confirmed=True,
            facts=fixture_facts(scenario),
            jurisdiction=Jurisdiction(state=scenario.state, confidence=1),
        )
        result = research(state, FixtureSearch(fixture_source(scenario)))["rights"]
        self.assertFalse(result.citations)

    def test_empty_metrics_are_not_a_pass(self) -> None:
        metrics = ExtractionMetrics()
        self.assertFalse(metrics.meets_targets)
        self.assertIn("Not measured", metrics.report())

    def test_typed_numeric_match(self) -> None:
        facts = fixture_facts(scenarios()[0])
        alternative = facts.model_copy(update={"amount_claimed": Decimal("100")})
        metrics = ExtractionMetrics()
        metrics.record(facts, alternative, 0.01)
        self.assertTrue(metrics.meets_targets)
        self.assertEqual(metrics.correct["amount_claimed"], 1)

    def test_failures_count_for_all_fields(self) -> None:
        facts = fixture_facts(scenarios()[0])
        metrics = ExtractionMetrics()
        metrics.record(facts, facts, 0.1)
        metrics.record(facts, None, 0.2)
        self.assertEqual(metrics.total["notice_type"], 2)
        self.assertEqual(metrics.correct["notice_type"], 1)
        self.assertEqual(metrics.failures, 1)
        self.assertFalse(metrics.meets_targets)

    def test_wrong_notice_type_fails_target(self) -> None:
        facts = fixture_facts(scenarios()[0])
        metrics = ExtractionMetrics()
        metrics.record(facts, facts.model_copy(update={"notice_type": "unknown"}), 0.01)
        self.assertFalse(metrics.meets_targets)
        self.assertIn("NOT MET", metrics.report(partial=True))

    def test_reports_distinguish_unmeasured_and_failed(self) -> None:
        report = offline_report(
            [
                ScenarioResult("pass", {"gate": True}),
                ScenarioResult("fail", {"gate": False}),
                ScenarioResult("missing", error="LangGraphUnavailable"),
            ]
        )
        self.assertIn("1/3 passed", report)
        self.assertIn("NOT RUN", report)
        self.assertIn("not measured", report)
        self.assertIn("Failed checks", report)

    def test_review_pending_is_warn_not_approved(self) -> None:
        rows = rule_checks(ROOT, date(2026, 12, 13))
        self.assertEqual([row.status for row in rows], ["WARN", "WARN"])
        self.assertIn("2 blocked", rows[0].detail)
        self.assertIn("1 blocked", rows[1].detail)

    def test_directory_audit_accepts_current_and_flags_stale(self) -> None:
        self.assertTrue(all(row.status == "PASS" for row in aid_checks(ROOT, date(2026, 12, 13))))
        self.assertTrue(all(row.status == "FAIL" for row in aid_checks(ROOT, date(2030, 1, 1))))

    def test_missing_manifest_is_failure(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(all(r.status == "FAIL" for r in corpus_checks(Path(folder))))

    def test_missing_index_optional_vs_required(self) -> None:
        import shutil

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(ROOT / "knowledge" / "sources", root / "knowledge" / "sources")
            self.assertTrue(all(r.status == "WARN" for r in corpus_checks(root)))
            self.assertTrue(
                all(r.status == "FAIL" for r in corpus_checks(root, require_corpus=True))
            )

    def test_private_env_ignored_but_tracked_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".env").write_text("PRIVATE_TOKEN=not-a-real-key", encoding="utf-8")
            (root / ".env.example").write_text("PRIVATE_TOKEN=", encoding="utf-8")
            self.assertEqual(scan(root, []), [])
            self.assertEqual(scan(root, [Path(".env")]), [".env"])

    def test_tavily_pattern_flags_filename_only(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            token = "tvly-" + "a" * 32
            (root / "example.py").write_text(token, encoding="utf-8")
            self.assertEqual(scan(root, []), ["example.py"])


@unittest.skipUnless(importlib.util.find_spec("langgraph"), "LangGraph unavailable")
class EndToEndTests(unittest.TestCase):
    def test_all_graph_scenarios(self) -> None:
        with patch.dict(os.environ, OFFLINE_ENV):
            for scenario in scenarios():
                with self.subTest(case=scenario.name):
                    result = run_scenario(scenario)
                    self.assertTrue(result.passed, (result.error, result.checks))

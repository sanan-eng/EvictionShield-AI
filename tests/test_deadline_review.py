"""Synthetic rule/approval fixtures only; never use them as real law."""

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.agents.planner import planner
from core.state import (
    CaseState,
    DeadlineInputs,
    DeadlineResult,
    Jurisdiction,
    NoticeFacts,
    RawInput,
)
from rules.approval import fingerprint, review_blockers
from rules.attestation import ReviewStatement, SignedReview
from rules.engine import compute, load_rule
from rules.exceptions import MissingFactsError, RuleError, UnverifiedRuleError
from rules.schema import Rule
from scripts.review_deadline_rules import audit

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2030, 1, 4)


def fixture_data(state: str = "CA", **changes: Any) -> dict[str, Any]:
    """Pretend review metadata used only in temporary test files."""
    return {
        "rule_id": "TEST-ONLY review gate fixture",
        "state": state,
        "notice_type": "pay_or_quit" if state == "CA" else "rent_demand",
        "period_days": 5,
        "day_count": "court_days",
        "start_counting": "day_after_service",
        "delivery_adjustments": {"personal": {"add_days": 0, "day_count": "calendar_days"}},
        "source_url": "https://example.invalid/synthetic-rule",
        "effective_date": "2030-01-01",
        "holiday_calendar": "reviewed_dates",
        "weekend_days": [5, 6],
        "rollover": "none",
        "judicial_closed": ["2030-01-07"],
        "judicial_open": [],
        "reviewed_by": "SYNTHETIC fixture reviewer; not a real person",
        "reviewed_on": "2030-01-02",
        "review": {
            "source_section": "TEST-ONLY section",
            "source_retrieved_date": "2030-01-01",
            "calendar_source_url": "https://example.invalid/synthetic-calendar",
            "calendar_source_section": "TEST-ONLY calendar",
            "calendar_retrieved_date": "2030-01-01",
            "valid_from": "2030-01-01",
            "valid_through": "2030-12-31",
            "locations": [{"county": "Fixture County", "city": "Fixture City"}],
        },
        **changes,
    }


class DeadlineReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.key = Ed25519PrivateKey.generate()
        folder = self.root / "reviews"
        folder.mkdir()
        (folder / "trusted_reviewers.yaml").write_text(
            yaml.safe_dump(
                {
                    "reviewers": [
                        {
                            "reviewer_id": "test-fixture",
                            "name": "SYNTHETIC fixture reviewer; not a real person",
                            "public_key_hex": self.key.public_key().public_bytes_raw().hex(),
                            "states": ["CA", "NY"],
                            "credential_reference": "TEST-ONLY credential",
                            "credential_checked_by": "SYNTHETIC administrator",
                            "credential_checked_on": "2030-01-01",
                            "valid_through": "2031-12-31",
                            "active": True,
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )

    def write_rule(self, data: dict[str, Any], *, digest: bool = True) -> Rule:
        rule = Rule.model_validate(data)
        if digest:
            rule = rule.model_copy(update={"review_fingerprint": fingerprint(rule)})
        path = self.root / rule.state.lower() / f"{rule.notice_type}.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(rule.model_dump(mode="json")), encoding="utf-8")
        if rule.reviewed_on and digest:
            statement = ReviewStatement(
                reviewer_id="test-fixture",
                rule_id=rule.rule_id,
                state=rule.state,
                notice_type=rule.notice_type,
                rule_sha256=fingerprint(rule),
                reviewed_on=rule.reviewed_on,
                decision="approve",
                source_text_and_effective_dates_checked=True,
                counting_service_and_calendar_checked=True,
                exceptions_and_local_scope_checked=True,
                independent_review_confirmed=True,
            )
            signed = SignedReview(
                statement=statement, signature_hex=self.key.sign(statement.payload()).hex()
            )
            attestation = self.root / "reviews" / rule.state.lower() / f"{rule.notice_type}.yaml"
            attestation.parent.mkdir(exist_ok=True)
            attestation.write_text(yaml.safe_dump(signed.model_dump(mode="json")), encoding="utf-8")
        return rule

    def calculate(
        self,
        state: str = "CA",
        *,
        service: date = AS_OF,
        delivery: str = "personal",
        inputs: DeadlineInputs | None = None,
        location: Jurisdiction | None = None,
        as_of: date = AS_OF,
        allow_test_rules: bool = False,
    ) -> DeadlineResult:
        facts = NoticeFacts.model_validate(
            {
                "notice_type": "pay_or_quit" if state == "CA" else "rent_demand",
                "service_date": service,
                "delivery_method": delivery,
                "confidence": {"notice_type": 1, "service_date": 1, "delivery_method": 1},
            }
        )
        return compute(
            facts,
            location
            or Jurisdiction(
                state=state,
                county="Fixture County",
                city="Fixture City",
                confidence=1,
            ),
            rules_root=self.root,
            as_of=as_of,
            inputs=inputs
            if inputs is not None
            else DeadlineInputs(
                printed_period_days=5,
                applicability_confirmed=True,
                review_answers={
                    "court_papers_received": "no",
                    "service_agrees": "yes",
                    "special_housing": "no",
                },
            ),
            allow_test_rules=allow_test_rules,
        )

    def test_real_rules_remain_blocked_in_both_states(self) -> None:
        for state, kind in [("CA", "pay_or_quit"), ("NY", "rent_demand")]:
            with self.subTest(state=state):
                rule = load_rule(ROOT / "rules" / state.lower() / f"{kind}.yaml")
                self.assertEqual(rule.period_days, 3 if state == "CA" else 14)
                self.assertEqual(rule.effective_date, "TODO_VERIFY")
                self.assertTrue(review_blockers(rule, AS_OF))
                facts = NoticeFacts(
                    notice_type=kind, service_date=AS_OF, delivery_method="personal"
                )
                with self.assertRaisesRegex(UnverifiedRuleError, "TODO_VERIFY"):
                    compute(
                        facts,
                        Jurisdiction(state=state, confidence=1),
                        as_of=AS_OF,
                        allow_test_rules=True,
                    )

    def test_reviewed_calendar_arithmetic_and_metadata_for_both_states(self) -> None:
        for state in ("CA", "NY"):
            with self.subTest(state=state):
                rule = self.write_rule(fixture_data(state))
                result = self.calculate(state)
                self.assertEqual(result.response_deadline, date(2030, 1, 14))
                self.assertEqual(result.reviewed_by, rule.reviewed_by)
                self.assertEqual(result.reviewed_on, rule.reviewed_on)
                self.assertEqual(result.source_section, "TEST-ONLY section")
                self.assertEqual(result.reviewed_through, date(2030, 12, 31))
                self.assertIn("Pre-court", result.calculation_steps[0])
                self.assertTrue(result.verify_warning and result.disclaimer)

    def test_calendar_days_rollover_uses_reviewed_business_calendar(self) -> None:
        self.write_rule(
            fixture_data(period_days=2, day_count="calendar_days", rollover="next_open_day")
        )
        result = self.calculate(
            inputs=DeadlineInputs(
                printed_period_days=2,
                applicability_confirmed=True,
                review_answers={
                    "court_papers_received": "no",
                    "service_agrees": "yes",
                    "special_housing": "no",
                },
            )
        )
        self.assertEqual(result.response_deadline, date(2030, 1, 8))

    def test_business_days_use_explicit_reviewed_closures(self) -> None:
        self.write_rule(fixture_data(day_count="business_days"))
        self.assertEqual(self.calculate().response_deadline, date(2030, 1, 14))

    def test_explicit_open_override_is_honored(self) -> None:
        self.write_rule(fixture_data(judicial_open=["2030-01-05"]))
        self.assertEqual(self.calculate().response_deadline, date(2030, 1, 11))

    def test_calendar_days_year_end_requires_both_years(self) -> None:
        data = fixture_data(day_count="calendar_days")
        data["review"]["valid_through"] = "2031-01-05"
        self.write_rule(data)
        result = self.calculate(service=date(2030, 12, 30), as_of=date(2030, 12, 30))
        self.assertEqual(result.response_deadline, date(2031, 1, 4))

    def test_crossing_calendar_coverage_is_blocked(self) -> None:
        self.write_rule(fixture_data())
        with self.assertRaisesRegex(UnverifiedRuleError, "coverage"):
            self.calculate(service=date(2030, 12, 30), as_of=date(2030, 12, 30))

    def test_expired_review_is_blocked(self) -> None:
        self.write_rule(fixture_data())
        with self.assertRaisesRegex(UnverifiedRuleError, "coverage"):
            self.calculate(as_of=date(2031, 1, 1))

    def test_calendar_source_missing_is_blocked(self) -> None:
        self.write_rule(fixture_data(review=None))
        with self.assertRaisesRegex(UnverifiedRuleError, "provenance"):
            self.calculate()

    def test_review_identity_missing_is_blocked(self) -> None:
        self.write_rule(fixture_data(reviewed_by=" "))
        with self.assertRaisesRegex(UnverifiedRuleError, "reviewer identity"):
            self.calculate()

    def test_future_review_is_blocked(self) -> None:
        self.write_rule(fixture_data(reviewed_on="2030-02-01"))
        with self.assertRaisesRegex(UnverifiedRuleError, "future"):
            self.calculate()

    def test_missing_fingerprint_blocks_even_with_reviewer(self) -> None:
        self.write_rule(fixture_data(), digest=False)
        with self.assertRaisesRegex(UnverifiedRuleError, "fingerprint missing"):
            self.calculate()

    def test_post_review_change_is_blocked(self) -> None:
        original = self.write_rule(fixture_data())
        changed = original.model_dump(mode="json")
        changed["period_days"] = 6
        self.write_rule(changed, digest=False)
        with self.assertRaisesRegex(UnverifiedRuleError, "changed since"):
            self.calculate()

    def test_generic_state_calendar_is_not_production_review(self) -> None:
        self.write_rule(fixture_data(holiday_calendar="state_us"))
        with self.assertRaisesRegex(UnverifiedRuleError, "reviewed holiday calendar"):
            self.calculate()

    def test_unreviewed_delivery_methods_refused(self) -> None:
        self.write_rule(fixture_data())
        for delivery in ("unknown", "mail", "substituted", "post_and_mail"):
            with (
                self.subTest(delivery=delivery),
                self.assertRaisesRegex(MissingFactsError, "personally handed"),
            ):
                self.calculate(delivery=delivery)

    def test_no_production_delivery_defaults(self) -> None:
        self.write_rule(fixture_data(default_delivery="personal"))
        with self.assertRaisesRegex(UnverifiedRuleError, "not be defaulted"):
            self.calculate()

    def test_missing_manual_inputs_are_questions(self) -> None:
        self.write_rule(fixture_data())
        with self.assertRaises(MissingFactsError) as cm:
            self.calculate(inputs=DeadlineInputs())
        self.assertEqual(len(cm.exception.questions), 5)

    def test_different_printed_period_refuses(self) -> None:
        self.write_rule(fixture_data())
        with self.assertRaisesRegex(MissingFactsError, "period differs"):
            self.calculate(
                inputs=DeadlineInputs(
                    printed_period_days=9,
                    applicability_confirmed=True,
                    review_answers={
                        "court_papers_received": "no",
                        "service_agrees": "yes",
                        "special_housing": "no",
                    },
                )
            )

    def test_conflicting_printed_date_refuses(self) -> None:
        self.write_rule(fixture_data())
        with self.assertRaisesRegex(RuleError, "printed deadline"):
            self.calculate(
                inputs=DeadlineInputs(
                    printed_period_days=5,
                    printed_deadline=date(2030, 1, 15),
                    applicability_confirmed=True,
                    review_answers={
                        "court_papers_received": "no",
                        "service_agrees": "yes",
                        "special_housing": "no",
                    },
                )
            )

    def test_printed_date_match_and_urgency(self) -> None:
        self.write_rule(fixture_data())
        result = self.calculate(
            as_of=date(2030, 1, 12),
            inputs=DeadlineInputs(
                printed_period_days=5,
                printed_deadline=date(2030, 1, 14),
                applicability_confirmed=True,
                review_answers={
                    "court_papers_received": "no",
                    "service_agrees": "yes",
                    "special_housing": "no",
                },
            ),
        )
        self.assertTrue(result.urgent)
        self.assertEqual(result.assumptions, [])

    def test_missing_location_refuses(self) -> None:
        self.write_rule(fixture_data())
        with self.assertRaisesRegex(MissingFactsError, "city and county"):
            self.calculate(location=Jurisdiction(state="CA", confidence=1))

    def test_unreviewed_city_refuses(self) -> None:
        self.write_rule(fixture_data())
        with self.assertRaisesRegex(RuleError, "city and county"):
            self.calculate(
                location=Jurisdiction(
                    state="CA",
                    city="Different City",
                    county="Fixture County",
                    confidence=1,
                )
            )

    def test_local_flag_requires_review(self) -> None:
        self.write_rule(fixture_data())
        with self.assertRaisesRegex(RuleError, "exceptions"):
            self.calculate(
                location=Jurisdiction(
                    state="CA",
                    city="Fixture City",
                    county="Fixture County",
                    confidence=1,
                    local_rules_flags=["UNRESOLVED_SPECIAL_RULE"],
                )
            )

    def test_future_service_refuses(self) -> None:
        self.write_rule(fixture_data())
        with self.assertRaisesRegex(MissingFactsError, "actual date"):
            self.calculate(service=date(2030, 1, 5))

    def test_test_only_cannot_enter_real_calculation(self) -> None:
        self.write_rule(fixture_data(test_only=True))
        with self.assertRaisesRegex(UnverifiedRuleError, "TEST-ONLY"):
            self.calculate()

    def test_unknown_and_court_papers_never_compute(self) -> None:
        for kind in ("unknown", "petition_summons"):
            with self.subTest(kind=kind), self.assertRaises(RuleError):
                compute(
                    NoticeFacts(notice_type=kind, service_date=AS_OF),
                    Jurisdiction(state="CA", confidence=1),
                    as_of=AS_OF,
                )

    def test_planner_refuses_pending_rule_and_does_not_create_a_date(self) -> None:
        result = planner(
            CaseState(
                raw_input=RawInput(),
                facts_confirmed=True,
                facts=NoticeFacts(
                    notice_type="pay_or_quit", service_date=AS_OF, delivery_method="personal"
                ),
                jurisdiction=Jurisdiction(state="CA", confidence=1),
            )
        )
        self.assertIsNone(result["deadline"].response_deadline)
        self.assertIsNone(result["deadline"].reviewed_by)
        self.assertIn("Unverified rule", result["deadline"].calculation_steps[0])

    def test_malformed_yaml_returns_safe_planner_refusal(self) -> None:
        target = self.root / "ca" / "pay_or_quit.yaml"
        target.parent.mkdir()
        target.write_text("broken: [", encoding="utf-8")
        result = planner(
            CaseState(
                raw_input=RawInput(),
                facts_confirmed=True,
                facts=NoticeFacts(
                    notice_type="pay_or_quit", service_date=AS_OF, delivery_method="personal"
                ),
                jurisdiction=Jurisdiction(state="CA", confidence=1),
            ),
            rules_root=self.root,
        )
        self.assertIsNone(result["deadline"].response_deadline)
        self.assertIn("Invalid rule YAML", result["deadline"].calculation_steps[1])

    def test_read_only_audit_expected_pending_and_strict_failure(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(audit(ROOT / "rules", None, require_ready=False, show_hash=False), 0)
            self.assertEqual(audit(ROOT / "rules", "CA", require_ready=True, show_hash=False), 1)
        self.assertIn("0 metadata-ready; 3 blocked; 0 invalid", out.getvalue())

    @unittest.skipUnless(importlib.util.find_spec("langgraph"), "LangGraph unavailable")
    def test_graph_resume_does_not_approve_or_compute_pending_rule(self) -> None:
        from langgraph.types import Command

        from core.graph import build_graph

        graph = build_graph(demo=False)
        config = {"configurable": {"thread_id": "synthetic-review-test"}}
        initial = CaseState(
            raw_input=RawInput(),
            facts=NoticeFacts(
                notice_type="rent_demand", service_date=AS_OF, delivery_method="personal"
            ),
            jurisdiction=Jurisdiction(state="NY", confidence=1),
            deadline_inputs=DeadlineInputs(printed_period_days=5, applicability_confirmed=True),
        )
        graph.invoke(initial.model_dump(), config)
        result = graph.invoke(Command(resume={"confirmed": True}), config)
        state = CaseState.model_validate(result)
        self.assertFalse(state.deadline_inputs.applicability_confirmed)
        assert state.deadline is not None
        self.assertIsNone(state.deadline.response_deadline)
        self.assertTrue(state.aid)
        self.assertTrue(state.drafts)
        self.assertTrue(all(not draft.approved for draft in state.drafts))
        self.assertEqual(graph.get_state(config).next, ("approve",))
        self.assertTrue(
            all(
                "No response deadline established" in draft.verify_warning for draft in state.drafts
            )
        )

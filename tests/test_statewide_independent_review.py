"""Synthetic statewide references and detached external-review adversarial tests."""

from datetime import date
from pathlib import Path

import pytest
import test_deadline_review as review_fixtures
import yaml
from test_deadline_review import AS_OF, fixture_data

from rules.approval import fingerprint, review_blockers
from rules.attestation import attestation_blockers
from rules.coverage import load_coverage
from rules.engine import load_rule
from rules.source_estimate import source_count
from rules.source_research import load_research
from scripts.demo_source_estimates import REFERENCE_DATE, sample_case

ROOT = Path(__file__).resolve().parents[1] / "rules"


@pytest.mark.parametrize("state,expected", [("CA", 58), ("NY", 62)])
def test_county_inventory_and_all_recognized_types(state, expected):
    coverage = load_coverage(state)
    assert len(coverage.counties) == expected
    assert len(coverage.topics) == 6
    assert coverage.current(REFERENCE_DATE)
    assert not coverage.current(date(2027, 5, 1))
    assert not coverage.contains_county("Fictional nonexistent county")


@pytest.mark.parametrize(
    "state,notice,expected",
    [("CA", "pay_or_quit", 58), ("CA", "cure_or_quit", 58), ("NY", "rent_demand", 62)],
)
def test_standard_count_all_counties(state, notice, expected):
    coverage = load_coverage(state)
    research = load_research(state, notice)
    successes = 0
    for county in coverage.counties:
        case = sample_case(state)
        case.facts.notice_type = notice
        case.jurisdiction.city = "Fictional confirmed city"
        case.jurisdiction.county = county + " County"
        case.deadline_inputs.review_answers.update(research.estimate_required_answers)
        result = source_count(case, as_of=REFERENCE_DATE)
        assert result.counted_date == date(2026, 12, 16 if state == "CA" else 23)
        assert not result.blockers
        assert any("Statewide baseline only" in a for a in result.assumptions)
        successes += 1
    assert successes == expected


def test_cure_gate_requires_actual_opportunity_to_correct():
    case = sample_case("CA")
    case.facts.notice_type = "cure_or_quit"
    assert not source_count(case, as_of=REFERENCE_DATE).counted_date
    case.deadline_inputs.review_answers.update(ca_cure_offered="no", ca_cure_description="yes")
    assert not source_count(case, as_of=REFERENCE_DATE).counted_date


@pytest.mark.parametrize(
    "state,notice",
    [
        ("CA", "no_fault_termination"),
        ("NY", "no_fault_termination"),
        ("NY", "cure_or_quit"),
        ("CA", "petition_summons"),
    ],
)
def test_information_only_never_borrows_other_notice_rule(state, notice):
    case = sample_case(state)
    case.facts.notice_type = notice
    assert not source_count(case, as_of=REFERENCE_DATE).counted_date


def test_default_trust_store_has_no_fake_approvals():
    for path in list((ROOT / "ca").glob("*.yaml")) + list((ROOT / "ny").glob("*.yaml")):
        rule = load_rule(path)
        assert review_blockers(rule, REFERENCE_DATE)


# Reuse the existing temporary fictional fixture generator without duplicating the
# unittest class in pytest collection.
@pytest.fixture
def fixture_review():
    fixture = review_fixtures.DeadlineReviewTests()
    fixture.setUp()
    try:
        rule = fixture.write_rule(fixture_data())
        yield fixture, rule
    finally:
        fixture.doCleanups()


def test_trusted_signature_accepts_only_exact_synthetic_rule(fixture_review):
    fixture, rule = fixture_review
    assert not review_blockers(rule, AS_OF, root=fixture.root)
    changed = rule.model_copy(update={"period_days": 9})
    changed = changed.model_copy(update={"review_fingerprint": fingerprint(changed)})
    assert "does not match" in " ".join(review_blockers(changed, AS_OF, root=fixture.root))


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "forged",
        "revoked",
        "expired",
        "wrong_state",
        "tampered_statement",
        "malformed",
        "wrong_public_key",
    ],
)
def test_failed_independent_review(fixture_review, change):
    fixture, rule = fixture_review
    folder = fixture.root / "reviews"
    path = folder / "ca/pay_or_quit.yaml"
    trust_path = folder / "trusted_reviewers.yaml"
    if change == "missing":
        path.unlink()
    elif change == "malformed":
        path.write_text("bad: [")
    elif change in {"forged", "tampered_statement"}:
        data = yaml.safe_load(path.read_text())
        if change == "forged":
            data["signature_hex"] = "0" * 128
        else:
            data["statement"]["rule_sha256"] = "0" * 64
        path.write_text(yaml.safe_dump(data))
    else:
        data = yaml.safe_load(trust_path.read_text())
        entry = data["reviewers"][0]
        if change == "revoked":
            entry["active"] = False
        elif change == "expired":
            entry["valid_through"] = "2030-01-03"
        elif change == "wrong_state":
            entry["states"] = ["NY"]
        else:
            entry["public_key_hex"] = "00" * 32
        trust_path.write_text(yaml.safe_dump(data))
    assert attestation_blockers(rule, fingerprint(rule), AS_OF, root=fixture.root)
    # Verify the actual engine is fail-closed, not merely the reporting script.
    from rules.exceptions import UnverifiedRuleError

    with pytest.raises(UnverifiedRuleError, match="Independent"):
        fixture.calculate()


def test_previously_reviewed_snapshot_rejects_revocation(monkeypatch, fixture_review):
    from app.review_integrity import revalidate_review
    from core.state import CaseState, DeadlineInputs, Jurisdiction, NoticeFacts, RawInput

    fixture, _ = fixture_review
    # The reviewed result uses fictional 2030 rules; freeze the engine date for this test.
    import app.review_integrity as integrity
    from rules.engine import compute

    monkeypatch.setattr(integrity, "compute", lambda *a, **kw: compute(*a, as_of=AS_OF, **kw))
    case = CaseState(
        raw_input=RawInput(),
        facts_confirmed=True,
        facts=NoticeFacts(
            notice_type="pay_or_quit", service_date=AS_OF, delivery_method="personal"
        ),
        jurisdiction=Jurisdiction(
            state="CA", county="Fixture County", city="Fixture City", confidence=1
        ),
        deadline_inputs=DeadlineInputs(
            printed_period_days=5,
            applicability_confirmed=True,
            review_answers={
                "court_papers_received": "no",
                "service_agrees": "yes",
                "special_housing": "no",
            },
        ),
        deadline=fixture.calculate(),
    )
    assert revalidate_review(
        case, fictional=False, rules_root=fixture.root
    ).deadline.response_deadline
    (fixture.root / "reviews/ca/pay_or_quit.yaml").unlink()
    refreshed = revalidate_review(case, fictional=False, rules_root=fixture.root)
    assert not refreshed.deadline.response_deadline
    assert not refreshed.deadline.reviewed_by

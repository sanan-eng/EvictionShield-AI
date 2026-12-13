"""TEST-ONLY arithmetic fixtures, never legal rules."""

from datetime import date
from pathlib import Path

import pytest
import yaml

from core.state import Jurisdiction, NoticeFacts
from rules.engine import compute, load_rule
from rules.exceptions import MissingFactsError, UnverifiedRuleError


@pytest.fixture(params=["CA", "NY"])
def fixture_rule(tmp_path: Path, request: pytest.FixtureRequest):
    state = request.param
    kind = "pay_or_quit" if state == "CA" else "rent_demand"
    folder = tmp_path / state.lower()
    folder.mkdir()
    path = folder / f"{kind}.yaml"
    data = dict(
        rule_id="TEST-ONLY",
        state=state,
        notice_type=kind,
        period_days=3,
        day_count="calendar_days",
        start_counting="day_after_service",
        delivery_adjustments={
            "personal": {"add_days": 0, "day_count": "calendar_days"},
            "mail": {"add_days": 2, "day_count": "calendar_days"},
        },
        source_url="https://example.invalid/test-only",
        effective_date="2020-01-01",
        holiday_calendar="state_us",
        weekend_days=[5, 6],
        rollover="none",
        judicial_closed=[],
        judicial_open=[],
        test_only=True,
    )

    def run(service="2024-01-05", delivery="personal", **changes):
        path.write_text(yaml.safe_dump(data | changes), encoding="utf-8")
        return compute(
            NoticeFacts(notice_type=kind, service_date=service, delivery_method=delivery),
            Jurisdiction(state=state, confidence=1),
            rules_root=tmp_path,
            as_of=date(2024, 1, 1),
            allow_test_rules=True,
        )

    return run


@pytest.mark.parametrize("mode", ["calendar_days", "court_days", "business_days"])
@pytest.mark.parametrize(
    "service,expected_calendar,expected_open",
    [
        ("2024-01-05", "2024-01-08", "2024-01-10"),
        ("2024-01-29", "2024-02-01", "2024-02-01"),
        ("2024-12-30", "2025-01-02", "2025-01-03"),
        ("2024-07-03", "2024-07-06", "2024-07-09"),
    ],
)
def test_count(fixture_rule, mode, service, expected_calendar, expected_open):
    if mode != "calendar_days":
        pytest.importorskip("holidays")
    result = fixture_rule(service, day_count=mode)
    assert result.response_deadline == date.fromisoformat(
        expected_calendar if mode == "calendar_days" else expected_open
    )
    assert result.synthetic and result.calculation_steps


def test_delivery(fixture_rule):
    assert fixture_rule(delivery="mail").response_deadline == date(2024, 1, 10)


def test_inclusive(fixture_rule):
    assert fixture_rule(start_counting="day_of_service").response_deadline == date(2024, 1, 7)


def test_missing(fixture_rule):
    with pytest.raises(MissingFactsError, match="served"):
        fixture_rule(None)


def test_missing_delivery(fixture_rule):
    with pytest.raises(MissingFactsError, match="delivered"):
        fixture_rule(delivery="unknown")


def test_default(fixture_rule):
    assert fixture_rule(delivery="unknown", default_delivery="personal").assumptions


def test_rollover(fixture_rule):
    pytest.importorskip("holidays")
    assert fixture_rule("2024-07-03", rollover="next_open_day").response_deadline == date(
        2024, 7, 8
    )


def test_override(fixture_rule):
    pytest.importorskip("holidays")
    assert fixture_rule(
        day_count="court_days", judicial_closed=["2024-01-08"]
    ).response_deadline == date(2024, 1, 11)


@pytest.mark.parametrize("state,kind", [("CA", "pay_or_quit"), ("NY", "rent_demand")])
def test_production_blocked(state, kind):
    rule = load_rule(Path("rules") / state.lower() / f"{kind}.yaml")
    assert rule.period_days == (3 if state == "CA" else 14)
    assert rule.effective_date == "TODO_VERIFY"
    with pytest.raises(UnverifiedRuleError, match="Unverified rule"):
        compute(
            NoticeFacts(
                notice_type=kind, service_date=date(2024, 1, 1), delivery_method="personal"
            ),
            Jurisdiction(state=state, confidence=1),
        )


@pytest.mark.parametrize("mode", ["calendar_days", "court_days", "business_days"])
@pytest.mark.parametrize("case", ["missing", "delivery", "inclusive", "default"])
def test_mode_edges(fixture_rule, mode, case):
    if case == "missing":
        with pytest.raises(MissingFactsError):
            fixture_rule(None, day_count=mode)
        return
    if mode != "calendar_days":
        pytest.importorskip("holidays")
    if case == "delivery":
        assert fixture_rule(delivery="mail", day_count=mode).response_deadline == date(
            2024, 1, 10 if mode == "calendar_days" else 12
        )
    elif case == "inclusive":
        assert fixture_rule(
            day_count=mode, start_counting="day_of_service"
        ).response_deadline == date(2024, 1, 7 if mode == "calendar_days" else 9)
    else:
        assert fixture_rule(
            day_count=mode, delivery="unknown", default_delivery="personal"
        ).assumptions


def test_deadline_warning_is_contextual(fixture_rule):
    normal = fixture_rule("2024-01-05")
    urgent = fixture_rule("2024-01-01")
    assert not normal.urgent
    assert urgent.urgent
    for result in (normal, urgent):
        assert "Verify" in result.verify_warning
        assert "TEST-ONLY" in result.verify_warning
    assert "seek help promptly" not in normal.verify_warning
    assert "seek help promptly" in urgent.verify_warning

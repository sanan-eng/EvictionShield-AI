"""Show deterministic arithmetic on an invented TEST-ONLY rule, not US law."""

import tempfile
from datetime import date
from pathlib import Path

import yaml

from core.state import Jurisdiction, NoticeFacts
from rules.engine import compute


def main() -> int:
    """Compute a fictional example without changing production YAML."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        path = root / "zz" / "pay_or_quit.yaml"
        path.parent.mkdir()
        data = {
            "rule_id": "TEST-ONLY fictional arithmetic",
            "state": "ZZ",
            "notice_type": "pay_or_quit",
            "period_days": 5,
            "day_count": "calendar_days",
            "start_counting": "day_after_service",
            "delivery_adjustments": {
                "personal": {"add_days": 0, "day_count": "calendar_days"},
            },
            "source_url": "https://example.invalid/test-only",
            "effective_date": "2030-01-01",
            "holiday_calendar": "state_us",
            "weekend_days": [5, 6],
            "rollover": "none",
            "judicial_closed": [],
            "judicial_open": [],
            "test_only": True,
        }
        path.write_text(yaml.safe_dump(data), encoding="utf-8")
        result = compute(
            NoticeFacts(
                notice_type="pay_or_quit", service_date=date(2030, 1, 4), delivery_method="personal"
            ),
            Jurisdiction(state="ZZ", confidence=1),
            rules_root=root,
            as_of=date(2030, 1, 4),
            allow_test_rules=True,
        )
        assert result.synthetic and result.response_deadline == date(2030, 1, 9)
        print("TEST-ONLY FICTIONAL ARITHMETIC — NOT a CA, NY or other US legal rule.")
        print(result.model_dump_json(indent=2))
    print("Production rules unchanged; no real deadline calculated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

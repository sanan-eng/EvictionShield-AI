"""Regression coverage for rich-text notice labels; no legal calculation."""

from datetime import date
from decimal import Decimal

import pytest

from core.agents.document import analyze_with_diagnostics
from core.documents.validate_fields import (
    labeled_values,
    private_label_values,
    validate_extracted_fields,
)
from core.llm.gateway import Gateway
from core.llm.providers.fake import FakeProvider
from core.state import NoticeFacts

# Fictional example only; money and dates are copied, not rules.
NOTICE = """# OAKWOOD RESIDENTIAL PROPERTY MANAGEMENT
NOTICE TO PAY RENT OR QUIT
**Notice Reference:** ORPM-2026-1210-047
**Issue Date:** December 10, 2026
**Tenant Name:** Michael Example
**Landlord Name:** Robert Example
**Property Address:** 1248 Imaginary Avenue, Apartment 4B, Los Angeles, CA 90012

| Rental period | Rent due | Payment received | Outstanding balance |
|---|---:|---:|---:|
| November 2026 | $1,800.00 | $600.00 | $1,200.00 |
| December 2026 | $1,800.00 | $0.00 | $1,800.00 |
| **Total** | **$3,600.00** | **$600.00** | **$3,000.00** |

**Amount Claimed:** $3,000.00
**Stated Reason:** Nonpayment of outstanding residential rent for November and December 2026.
**Requested payment date:** December 17, 2026.
**Service Date:** December 11, 2026
**Delivery Method:** Personal delivery
**Delivered By:** Jennifer Example
"""


def test_full_rich_notice_validated_without_model_guess():
    provider = FakeProvider(['{"notice_type":"pay_or_quit"}'])
    outcome = analyze_with_diagnostics(NOTICE, Gateway([provider]))
    facts = outcome.facts
    assert facts.issue_date == date(2026, 12, 10)
    assert facts.service_date == date(2026, 12, 11)
    assert facts.amount_claimed == Decimal("3000.00")
    assert facts.delivery_method == "personal"
    assert facts.tenant_name == "Michael Example"
    assert facts.landlord_name == "Robert Example"
    assert facts.property_address and facts.property_address.endswith("CA 90012")
    assert facts.stated_reason and "Nonpayment" in facts.stated_reason
    assert all(
        facts.confidence[field] == 0.95
        for field in (
            "issue_date",
            "service_date",
            "amount_claimed",
            "delivery_method",
        )
    )
    assert provider.temperatures == [0]


@pytest.mark.parametrize(
    "line",
    [
        "**Service Date:** December 11, 2026",
        "**Service Date**: December 11, 2026",
        "**Service Date: December 11, 2026**",
        "Service Date: **December 11, 2026**",
        "- **Service Date:** December 11, 2026",
        "__Service Date:__ December 11, 2026",
        "Service Date:\u00a0December 11,\u202f2026",
    ],
)
def test_copied_label_formats(line):
    result, _ = validate_extracted_fields(line, NoticeFacts(notice_type="unknown"))
    assert result.service_date == date(2026, 12, 11)


@pytest.mark.parametrize(
    "amount", ["$3,000.00", "USD $3,000.00", "US$ 3,000.00", "$\u00a03,000.00", "3000 USD"]
)
def test_literal_usd_amount(amount):
    result, _ = validate_extracted_fields(
        f"**Amount Claimed:** {amount}",
        NoticeFacts(notice_type="unknown"),
    )
    assert result.amount_claimed == Decimal("3000")


@pytest.mark.parametrize(
    "amount", ["$1,800 + $1,200", "$1,800–$3,000", "EUR 3000", "$3,00.00", "-$3,000", ""]
)
def test_do_not_guess_amount(amount):
    result, _ = validate_extracted_fields(
        f"**Amount Claimed:** {amount}\nTotal: $3000",
        NoticeFacts(notice_type="unknown", amount_claimed=Decimal("3000")),
    )
    assert result.amount_claimed is None


def test_conflicting_dates_and_amounts_remain_unresolved():
    result, _ = validate_extracted_fields(
        "**Service Date:** December 11, 2026\nService Date: 2026-12-12\n"
        "**Amount Claimed:** $3,000\nAmount Claimed: $1,800",
        NoticeFacts(notice_type="unknown"),
    )
    assert result.service_date is None and result.amount_claimed is None


def test_equivalent_typed_repeated_labels_agree():
    result, _ = validate_extracted_fields(
        "**Service Date:** December 11, 2026\nService Date: 2026-12-11\n"
        "Amount Claimed: $3,000.00\n**Amount Claimed:** USD 3000",
        NoticeFacts(notice_type="unknown"),
    )
    assert result.service_date == date(2026, 12, 11)
    assert result.amount_claimed == Decimal("3000")


def test_no_inference_from_payment_date_or_table():
    result, _ = validate_extracted_fields(
        "**Requested payment date:** December 17, 2026\n| Total | $3,000 |\n"
        "Mail payment or bring it in person.",
        NoticeFacts(
            notice_type="unknown",
            service_date=date(2026, 12, 17),
            amount_claimed=Decimal("3000"),
            delivery_method="personal",
        ),
    )
    assert result.service_date is None and result.amount_claimed is None
    assert result.delivery_method == "unknown"


def test_formatted_pii_values_reach_redaction():
    assert set(
        private_label_values(
            "**Tenant Name:** Michael Example\n**Property Address**: 123 Imaginary Ave"
        )
    ).issuperset({"0", "1"})
    assert "Michael Example" in private_label_values("**Tenant Name:** Michael Example").values()
    assert labeled_values("**Issue Date:**", ("issue date",)) == [""]

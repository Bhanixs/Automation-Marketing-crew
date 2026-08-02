"""
STEP 4 verification tests — pricing packages, legal clauses, validators.

No API keys or database required. Run with:  pytest -q tests/test_utils.py
"""

from __future__ import annotations

import pytest

from app.core.exceptions import ValidationError
from app.schemas.common import ServiceVertical
from app.schemas.proposal import LegalClauses
from app.utils import (
    all_packages,
    build_legal_clauses,
    build_pricing_package,
    format_proposal_number,
    get_package_by_name,
    get_packages_for_vertical,
    normalize_indian_phone,
)


# --- Pricing catalog ------------------------------------------------------
def test_catalog_has_three_packages_per_vertical():
    for vertical in ServiceVertical:
        pkgs = get_packages_for_vertical(vertical)
        assert len(pkgs) == 3, f"{vertical} should have 3 packages"
    assert len(all_packages()) == 12


def test_get_package_by_name_case_insensitive():
    entry = get_package_by_name("growth")
    assert entry is not None
    assert entry.vertical == "marketing"
    assert entry.is_recurring_monthly is True


def test_build_pricing_package_computes_gst():
    entry = get_package_by_name("Growth")
    pkg = build_pricing_package(entry)  # defaults to min price = 50000
    assert pkg.price_inr_excl_gst == 50_000
    assert pkg.gst_percentage == 18.0
    assert pkg.gst_amount == 9_000.0
    assert pkg.price_inr_incl_gst == 59_000.0


def test_build_pricing_package_rejects_out_of_range_price():
    entry = get_package_by_name("Brand Audit")  # range 25000-40000
    with pytest.raises(ValidationError):
        build_pricing_package(entry, base_price_inr=10_000)


# --- Legal clauses --------------------------------------------------------
def test_build_legal_clauses_populates_all_mandatory_fields():
    clauses = build_legal_clauses(ServiceVertical.MARKETING)
    assert isinstance(clauses, LegalClauses)
    # Every mandatory clause field must be a non-empty string.
    for field in (
        "validity_period", "payment_terms", "confidentiality",
        "intellectual_property", "termination_clause", "limitation_of_liability",
        "scope_changes", "approval_process", "gst_information",
        "business_registration",
    ):
        value = getattr(clauses, field)
        assert isinstance(value, str) and value.strip(), f"{field} missing"


def test_legal_clauses_vertical_specific():
    marketing = build_legal_clauses("marketing")
    assert "Ad spend" in marketing.industry_specific_clause
    technology = build_legal_clauses("technology")
    assert "subscriptions" in technology.industry_specific_clause


# --- Validators -----------------------------------------------------------
@pytest.mark.parametrize("raw,expected", [
    ("+91 90000 00000", "+919000000000"),
    ("90000 00000", "+919000000000"),
    ("9000000000", "+919000000000"),
    ("91-90000-00000", "+919000000000"),
])
def test_normalize_indian_phone(raw, expected):
    assert normalize_indian_phone(raw) == expected


def test_format_proposal_number():
    from datetime import datetime, timezone
    when = datetime(2026, 6, 8, tzinfo=timezone.utc)
    assert format_proposal_number(7, when) == "CRV-2026-0007"

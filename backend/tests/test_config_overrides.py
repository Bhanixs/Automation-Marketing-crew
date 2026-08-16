"""
Config-override merge logic tests. No API keys or database required — these
exercise the in-memory cache directly (see core/config_cache.py) to prove
overrides apply correctly and, critically, that an EMPTY cache reproduces the
exact hardcoded defaults (nothing breaks if the DB has no overrides yet).
"""

from __future__ import annotations

import pytest

from app.core.config_cache import get_config_cache
from app.prompts.lead_qualification_prompts import QUALIFICATION_BACKSTORY
from app.prompts.overrides import get_backstory
from app.schemas.common import ServiceVertical
from app.schemas.config_override import ConfigOverrideType
from app.utils.legal_clauses import build_legal_clauses
from app.utils.pricing_packages import get_default_package_by_key, get_package_by_key


@pytest.fixture(autouse=True)
def clean_cache():
    """Every test starts and ends with an empty cache — no cross-test bleed."""
    cache = get_config_cache()
    cache._data = {t.value: {} for t in ConfigOverrideType}
    yield
    cache._data = {t.value: {} for t in ConfigOverrideType}


# --- Pricing -----------------------------------------------------------------
def test_empty_cache_reproduces_hardcoded_default():
    default = get_default_package_by_key("branding_brand_audit")
    live = get_package_by_key("branding_brand_audit")
    assert live == default


def test_pricing_override_changes_price():
    cache = get_config_cache()
    cache._set(ConfigOverrideType.PRICING_PACKAGE.value, "branding_brand_audit",
               {"price_min_inr": 30000, "price_max_inr": 45000})

    entry = get_package_by_key("branding_brand_audit")
    assert entry.price_min_inr == 30000
    assert entry.price_max_inr == 45000
    # Untouched fields keep their hardcoded default.
    assert entry.default_timeline == get_default_package_by_key("branding_brand_audit").default_timeline


def test_pricing_override_ignores_unknown_fields():
    cache = get_config_cache()
    cache._set(ConfigOverrideType.PRICING_PACKAGE.value, "branding_brand_audit",
               {"vertical": "technology", "key": "hijacked"})  # not in _OVERRIDABLE_FIELDS

    entry = get_package_by_key("branding_brand_audit")
    assert entry.vertical == ServiceVertical.BRANDING  # unchanged
    assert entry.key == "branding_brand_audit"  # unchanged


# --- Legal clauses -------------------------------------------------------------
def test_mandatory_clause_override_applies():
    cache = get_config_cache()
    cache._set(ConfigOverrideType.LEGAL_CLAUSE.value, "mandatory",
               {"payment_terms": "100% upfront, no exceptions."})

    clauses = build_legal_clauses(ServiceVertical.MARKETING)
    assert clauses.payment_terms == "100% upfront, no exceptions."
    # Other mandatory fields stay at their hardcoded default.
    assert "confidential" in clauses.confidentiality.lower()


def test_vertical_clause_override_applies_only_to_that_vertical():
    cache = get_config_cache()
    cache._set(ConfigOverrideType.LEGAL_CLAUSE.value, "vertical:marketing",
               {"industry_specific_clause": "Custom marketing clause text."})

    marketing = build_legal_clauses(ServiceVertical.MARKETING)
    technology = build_legal_clauses(ServiceVertical.TECHNOLOGY)
    assert marketing.industry_specific_clause == "Custom marketing clause text."
    assert technology.industry_specific_clause != "Custom marketing clause text."


# --- Prompt backstory ----------------------------------------------------------
def test_backstory_falls_back_to_default_when_no_override():
    assert get_backstory("lead_intelligence_agent", QUALIFICATION_BACKSTORY) == QUALIFICATION_BACKSTORY


def test_backstory_override_applies():
    cache = get_config_cache()
    cache._set(ConfigOverrideType.PROMPT_BLOCK.value, "lead_intelligence_agent",
               {"backstory": "Custom persona text."})
    assert get_backstory("lead_intelligence_agent", QUALIFICATION_BACKSTORY) == "Custom persona text."


def test_blank_backstory_override_is_ignored():
    cache = get_config_cache()
    cache._set(ConfigOverrideType.PROMPT_BLOCK.value, "lead_intelligence_agent",
               {"backstory": "   "})
    assert get_backstory("lead_intelligence_agent", QUALIFICATION_BACKSTORY) == QUALIFICATION_BACKSTORY

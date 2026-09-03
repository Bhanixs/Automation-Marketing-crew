"""
Deterministic lead scoring tests. No API keys or database required.
Run with:  pytest -q tests/test_lead_scoring.py
"""

from __future__ import annotations

from app.schemas.lead import (
    AnnualRevenue,
    BusinessInfo,
    ContactInfo,
    GrowthChallenge,
    Lead,
    LeadInterest,
    LeadPriority,
    LeadSource,
)
from app.utils import compute_lead_score


def _lead(**overrides) -> Lead:
    defaults = dict(
        contact_info=ContactInfo(full_name="Test Contact"),
        business_info=BusinessInfo(company_name="Test Co"),
        lead_source=LeadSource.MANUAL,
        interest=LeadInterest(),
    )
    defaults.update(overrides)
    return Lead(**defaults)


def test_score_is_deterministic():
    lead = _lead(
        lead_source=LeadSource.REFERRAL,
        business_info=BusinessInfo(company_name="Acme", annual_revenue=AnnualRevenue.ABOVE_5CR,
                                    description="We need a full rebrand and marketing overhaul for our SaaS platform."),
        interest=LeadInterest(growth_challenge=GrowthChallenge.BRANDING_POSITIONING),
    )
    first = compute_lead_score(lead)
    second = compute_lead_score(lead)
    assert first == second


def test_strong_lead_scores_high_priority():
    lead = _lead(
        contact_info=ContactInfo(full_name="Founder", email="f@acme.com", phone="+919000000000"),
        lead_source=LeadSource.REFERRAL,
        business_info=BusinessInfo(
            company_name="Acme", annual_revenue=AnnualRevenue.ABOVE_5CR,
            description="We need a full rebrand and marketing overhaul for our SaaS platform.",
        ),
        interest=LeadInterest(growth_challenge=GrowthChallenge.BRANDING_POSITIONING, budget_range="5L+"),
    )
    score, priority = compute_lead_score(lead)
    assert priority == LeadPriority.HIGH
    assert score >= 0.70


def test_weak_lead_scores_low_priority():
    lead = _lead(
        lead_source=LeadSource.SOCIAL_MEDIA,
        business_info=BusinessInfo(company_name="Unknown"),
        interest=LeadInterest(growth_challenge=GrowthChallenge.OTHER),
    )
    score, priority = compute_lead_score(lead)
    assert priority == LeadPriority.LOW
    assert score < 0.40


def test_score_always_within_bounds():
    lead = _lead()
    score, _ = compute_lead_score(lead)
    assert 0.0 <= score <= 1.0


def test_immediate_timeline_scores_higher_than_exploring():
    base = dict(
        lead_source=LeadSource.WHATSAPP,
        business_info=BusinessInfo(company_name="Co", annual_revenue=AnnualRevenue.TEN_TO_50L),
        interest=LeadInterest(growth_challenge=GrowthChallenge.MARKETING_SEO_SOCIAL),
    )
    immediate_score, _ = compute_lead_score(_lead(interest=LeadInterest(
        growth_challenge=GrowthChallenge.MARKETING_SEO_SOCIAL, timeline="immediate"), **{k: v for k, v in base.items() if k != "interest"}))
    exploring_score, _ = compute_lead_score(_lead(interest=LeadInterest(
        growth_challenge=GrowthChallenge.MARKETING_SEO_SOCIAL, timeline="6_months_plus"), **{k: v for k, v in base.items() if k != "interest"}))
    no_timeline_score, _ = compute_lead_score(_lead(**base))
    assert immediate_score > exploring_score > no_timeline_score


def test_referral_scores_higher_than_social_media_all_else_equal():
    base = dict(
        business_info=BusinessInfo(company_name="Co", annual_revenue=AnnualRevenue.TEN_TO_50L),
        interest=LeadInterest(growth_challenge=GrowthChallenge.MARKETING_SEO_SOCIAL),
    )
    referral_score, _ = compute_lead_score(_lead(lead_source=LeadSource.REFERRAL, **base))
    social_score, _ = compute_lead_score(_lead(lead_source=LeadSource.SOCIAL_MEDIA, **base))
    assert referral_score > social_score


def test_marketing_touches_increase_score_but_cap_at_ten_points():
    base = dict(
        business_info=BusinessInfo(company_name="Co", annual_revenue=AnnualRevenue.TEN_TO_50L),
        interest=LeadInterest(growth_challenge=GrowthChallenge.MARKETING_SEO_SOCIAL),
    )
    no_touches, _ = compute_lead_score(_lead(marketing_touch_count=0, **base))
    two_touches, _ = compute_lead_score(_lead(marketing_touch_count=2, **base))
    many_touches, _ = compute_lead_score(_lead(marketing_touch_count=50, **base))
    assert two_touches > no_touches
    # Bonus caps at 10/100 = 0.10, so more touches beyond the cap can't keep
    # pushing the score up once already capped.
    assert many_touches - no_touches <= 0.11

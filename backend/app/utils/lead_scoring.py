"""
Deterministic lead scoring.

Replaces the LLM's free-form 0.0-1.0 "icp_match_score" guess with a
reproducible weighted formula over data Cravent actually captures at lead
creation. The original spec's 5-signal model (pricing-page views, demo
requests, repeat visits) assumes web-analytics tracking that doesn't exist in
this system — these four signals are the closest real equivalents:

  ICP / vertical fit     0-35   Does the stated growth_challenge map cleanly
                                onto one of Cravent's four service verticals?
  Budget signal          0-25   Annual revenue bucket (proxy for ability to
                                afford Cravent's package pricing).
  Channel quality        0-20   Historical lead-source weighting (starting
                                values; adjust once real close-rate data
                                exists per channel).
  Submission intent      0-20   Completeness/specificity of what they told us
                                (contact info present, description isn't a
                                one-liner, budget/timeline stated).
  Marketing engagement   0-10   Website/landing-page touches matched to this
                                lead (Phase 7.3, MarketingTouch), bonus on top
                                of the 100-point base — see _engagement_bonus.

Score bands match the original spec for continuity:
  70-100 -> HIGH (hot)   40-69 -> MEDIUM (warm)   <40 -> LOW (cold)

The LLM still owns judgement calls this formula can't make: which vertical,
written reasoning, and the qualified/disqualified decision itself.
"""

from __future__ import annotations

from app.schemas.lead import AnnualRevenue, GrowthChallenge, Lead, LeadPriority, LeadSource

_TIMELINE_SCORES: dict[str, float] = {
    "immediate": 8.0,
    "3_months": 5.0,
    "6_months_plus": 2.0,
}

# --- Weights (tune here, not scattered through the codebase) --------------
_ICP_FIT_MAX = 35.0
_BUDGET_MAX = 25.0
_CHANNEL_MAX = 20.0
_INTENT_MAX = 20.0

_BUDGET_SCORES: dict[AnnualRevenue, float] = {
    AnnualRevenue.ABOVE_5CR: 25.0,
    AnnualRevenue.FIFTY_L_TO_5CR: 20.0,
    AnnualRevenue.TEN_TO_50L: 12.0,
    AnnualRevenue.UNDER_10L: 5.0,
}

_CHANNEL_SCORES: dict[LeadSource, float] = {
    LeadSource.REFERRAL: 20.0,
    LeadSource.WHATSAPP: 18.0,
    LeadSource.WEBSITE_FORM: 15.0,
    LeadSource.LINKEDIN: 15.0,
    LeadSource.EMAIL: 12.0,
    LeadSource.GOOGLE_ADS: 10.0,
    LeadSource.META_ADS: 10.0,
    LeadSource.MANUAL: 10.0,
    LeadSource.INSTAGRAM: 8.0,
    LeadSource.SOCIAL_MEDIA: 8.0,
}

# Growth challenges that map cleanly onto one of the four verticals score
# high on ICP fit; OTHER (ambiguous, no clear service match) scores low.
_CLEAN_MAPPING_CHALLENGES = {
    GrowthChallenge.BRANDING_POSITIONING,
    GrowthChallenge.MARKETING_SEO_SOCIAL,
    GrowthChallenge.BUSINESS_STRATEGY_PITCH,
    GrowthChallenge.WEBSITE_CRM_ECOM_TECH,
}

_MIN_INTENT_DESCRIPTION_LEN = 40  # below this, treat as low-effort/generic

_ENGAGEMENT_BONUS_PER_TOUCH = 2.0
_ENGAGEMENT_BONUS_MAX = 10.0


def _icp_fit_score(lead: Lead) -> float:
    challenge = lead.interest.growth_challenge if lead.interest else None
    if challenge in _CLEAN_MAPPING_CHALLENGES:
        return _ICP_FIT_MAX
    if challenge == GrowthChallenge.SCALING_OPERATIONS:
        return _ICP_FIT_MAX * 0.7  # maps to STRATEGIC but less directly
    return _ICP_FIT_MAX * 0.3  # OTHER or missing — ambiguous


def _budget_score(lead: Lead) -> float:
    revenue = lead.business_info.annual_revenue
    if revenue is None:
        return 0.0
    return _BUDGET_SCORES.get(revenue, 0.0)


def _channel_score(lead: Lead) -> float:
    return _CHANNEL_SCORES.get(lead.lead_source, 0.0)


def _intent_score(lead: Lead) -> float:
    """Submission intent, out of 20: description (8) + contact completeness (4)
    + timeline urgency (8, weighted by value — see _TIMELINE_SCORES, not just
    presence/absence). Timeline is captured via the WhatsApp qualification
    funnel (Phase 4.4) as well as the website form's optional field.
    """
    score = 0.0
    description = lead.business_info.description or ""
    if len(description.strip()) >= _MIN_INTENT_DESCRIPTION_LEN:
        score += 8.0
    elif description.strip():
        score += 3.0  # said something, just brief

    if lead.contact_info.email and lead.contact_info.phone:
        score += 4.0

    interest = lead.interest
    if interest and interest.timeline:
        score += _TIMELINE_SCORES.get(interest.timeline, 0.0)

    return score


def _engagement_bonus(lead: Lead) -> float:
    """Marketing engagement bonus, out of 10 (Phase 7.3, website touches only)."""
    return min(lead.marketing_touch_count * _ENGAGEMENT_BONUS_PER_TOUCH, _ENGAGEMENT_BONUS_MAX)


def _priority_for(score_0_100: float) -> LeadPriority:
    if score_0_100 >= 70:
        return LeadPriority.HIGH
    if score_0_100 >= 40:
        return LeadPriority.MEDIUM
    return LeadPriority.LOW


def compute_lead_score(lead: Lead) -> tuple[float, LeadPriority]:
    """Return (icp_match_score in 0.0-1.0, priority) computed deterministically.

    icp_match_score is the 0-100 total normalized to the schema's 0.0-1.0
    range so it stays a drop-in replacement for the LLM's field of the same
    name and shape.
    """
    raw = (
        _icp_fit_score(lead)
        + _budget_score(lead)
        + _channel_score(lead)
        + _intent_score(lead)
        + _engagement_bonus(lead)
    )
    raw = max(0.0, min(100.0, raw))
    return round(raw / 100.0, 4), _priority_for(raw)

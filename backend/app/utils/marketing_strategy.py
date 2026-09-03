"""
Marketing strategy config — the ICP definition, content-pillar ratios, posting
cadence, and MQL/SQL scoring thresholds that Phase 7.0 (see
docs/IMPLEMENTATION_PLAN.md) identified as decisions that must NOT be
hardcoded in Python. Same admin-override pattern as pricing_packages.py /
legal_clauses.py: a hardcoded default here, an optional patch in
``config_overrides`` (type=marketing_strategy, key="default"), merged at read
time. An empty DB reproduces these placeholder defaults exactly — replace them
from the admin panel, not by editing this file, once real values are decided.

These are DELIBERATE PLACEHOLDER VALUES for testing the wiring, not real
business decisions — see docs/BRAND_GUIDELINES.md #6 and the CTO plan
discussion for what still needs a human call.
"""

from __future__ import annotations

from enum import Enum

from pydantic import Field

from app.core.config_cache import get_config_cache
from app.schemas.common import AppBaseModel
from app.schemas.config_override import ConfigOverrideType
from app.schemas.marketing_content import ContentPlatform, ContentPurpose

_STRATEGY_KEY = "default"


class LinkedInEngagementCaptureMode(str, Enum):
    """How LinkedIn comment/reaction data may be used.

    LinkedIn's Marketing API Terms (confirmed via deep research, 2026)
    explicitly prohibit using Community Management API data — including
    who reacted/commented — for lead generation, sales, or recruiting. Its
    sanctioned use is limited to managing the page and prioritizing human
    replies. ``CONTENT_ANALYTICS_ONLY`` reflects that boundary and is the
    compliant, ToS-safe default. ``UNOFFICIAL_TOOLING_LEAD_SCORING`` means
    accepting real account-ban risk (per unofficial-middleware research) to
    feed LinkedIn engagement into the lead scorer — a business risk decision,
    never a code default.
    """

    CONTENT_ANALYTICS_ONLY = "content_analytics_only"
    UNOFFICIAL_TOOLING_LEAD_SCORING = "unofficial_tooling_lead_scoring"


# Admin-editable fields for a marketing-strategy override (see admin panel).
_OVERRIDABLE_FIELDS = {
    "icp_definition",
    "content_pillar_ratios",
    "posting_cadence",
    "mql_threshold",
    "fit_weight_max",
    "intent_weight_max",
    "scheduler_tool",
    "analytics_tool",
    "linkedin_engagement_capture_mode",
    "linkedin_automation_risk_accepted",
}

_DEFAULT_ICP_DEFINITION = (
    "EXAMPLE PLACEHOLDER, not a confirmed decision - replace from the admin "
    "panel. Small-to-mid-sized service businesses in India (10-200 "
    "employees), founder- or marketing-lead as the decision-maker, annual "
    "revenue roughly Rs.50L-5Cr, actively investing in growth but without an "
    "in-house marketing/branding team. Industries: local services, "
    "D2C/e-commerce, B2B service providers. Out of ICP: pure enterprises "
    "with existing agencies, and very early pre-revenue startups."
)

# Keyed by ContentPurpose value; matches the 40/20/15/15/10 mix documented in
# docs/BRAND_GUIDELINES.md #5 - kept here as the live, editable copy.
_DEFAULT_CONTENT_PILLAR_RATIOS: dict[str, float] = {
    ContentPurpose.THOUGHT_LEADERSHIP.value: 40.0,
    ContentPurpose.BEHIND_THE_SCENES.value: 20.0,
    ContentPurpose.CASE_STUDY.value: 15.0,
    ContentPurpose.SERVICE_AWARENESS.value: 15.0,
    ContentPurpose.ENGAGEMENT_BAIT.value: 10.0,
}

# Keyed by ContentPlatform value; free text - EXAMPLE PLACEHOLDER, not yet a
# real decision (see IMPLEMENTATION_PLAN.md Phase 7.0).
_DEFAULT_POSTING_CADENCE: dict[str, str] = {
    ContentPlatform.LINKEDIN.value: "3x/week (example placeholder)",
    ContentPlatform.WEBSITE_BLOG.value: "1x/week (example placeholder)",
    ContentPlatform.SEO_LANDING.value: "as-needed per campaign (example placeholder)",
}

# PDF-style scoring model (fit 0-50 + intent 0-50 -> MQL at 70+). Placeholder
# until Phase 7.3/7.5's fit/intent scorer is built and these get exercised.
_DEFAULT_MQL_THRESHOLD = 70.0
_DEFAULT_FIT_WEIGHT_MAX = 50.0
_DEFAULT_INTENT_WEIGHT_MAX = 50.0

# Tool choices (see IMPLEMENTATION_PLAN.md Phase 7.2/7.2b) - kept here, not
# hardcoded into the services that will use them, so a future tool swap is an
# admin edit, not a redeploy. Scheduler is Postiz, not the deep-research-
# recommended Mixpost, because Postiz was found already deployed and
# configured in the ai-crew Railway project (2026-09-02) - reusing it beat
# running two schedulers for the same job.
_DEFAULT_SCHEDULER_TOOL = "postiz"
_DEFAULT_ANALYTICS_TOOL = "umami"

# Compliant-by-default: see LinkedInEngagementCaptureMode docstring above.
_DEFAULT_LINKEDIN_ENGAGEMENT_CAPTURE_MODE = LinkedInEngagementCaptureMode.CONTENT_ANALYTICS_ONLY
_DEFAULT_LINKEDIN_AUTOMATION_RISK_ACCEPTED = False


class MarketingStrategyConfig(AppBaseModel):
    """Current (override-applied) marketing strategy."""

    icp_definition: str
    content_pillar_ratios: dict[str, float] = Field(default_factory=dict)
    posting_cadence: dict[str, str] = Field(default_factory=dict)
    mql_threshold: float = Field(ge=0, le=100)
    fit_weight_max: float = Field(ge=0)
    intent_weight_max: float = Field(ge=0)

    scheduler_tool: str
    analytics_tool: str
    linkedin_engagement_capture_mode: LinkedInEngagementCaptureMode
    linkedin_automation_risk_accepted: bool = Field(
        description="Explicit sign-off to accept LinkedIn ToS/ban risk for "
        "unofficial-tooling automation (Phase 9) or lead-scoring use of "
        "LinkedIn engagement data. False = safe default, no such tooling runs."
    )


def get_default_marketing_strategy() -> MarketingStrategyConfig:
    """The hardcoded placeholder defaults (no admin override applied)."""
    return MarketingStrategyConfig(
        icp_definition=_DEFAULT_ICP_DEFINITION,
        content_pillar_ratios=dict(_DEFAULT_CONTENT_PILLAR_RATIOS),
        posting_cadence=dict(_DEFAULT_POSTING_CADENCE),
        mql_threshold=_DEFAULT_MQL_THRESHOLD,
        fit_weight_max=_DEFAULT_FIT_WEIGHT_MAX,
        intent_weight_max=_DEFAULT_INTENT_WEIGHT_MAX,
        scheduler_tool=_DEFAULT_SCHEDULER_TOOL,
        analytics_tool=_DEFAULT_ANALYTICS_TOOL,
        linkedin_engagement_capture_mode=_DEFAULT_LINKEDIN_ENGAGEMENT_CAPTURE_MODE,
        linkedin_automation_risk_accepted=_DEFAULT_LINKEDIN_AUTOMATION_RISK_ACCEPTED,
    )


def get_marketing_strategy() -> MarketingStrategyConfig:
    """Current strategy: hardcoded defaults with any admin override merged on."""
    default = get_default_marketing_strategy()
    patch = get_config_cache().get(ConfigOverrideType.MARKETING_STRATEGY, _STRATEGY_KEY)
    if not patch:
        return default
    safe_patch = {k: v for k, v in patch.items() if k in _OVERRIDABLE_FIELDS}
    return default.model_copy(update=safe_patch) if safe_patch else default

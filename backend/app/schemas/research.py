"""
Research report schemas — output of the Research Agent.

The report has a common core (overview, competitors, insights, sources) plus
four optional vertical-specific detail blocks. The agent fills only the block
matching the lead's vertical; the others stay null. Keeping them as separate
optional blocks (rather than a union) makes structured LLM output and storage
straightforward and predictable.

Every factual report must cite its sources (hallucination guard): a report with
no sources should score very low confidence.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import Field

from app.schemas.common import (
    AppBaseModel,
    ConfidenceMixin,
    MongoBaseModel,
    ServiceVertical,
    utcnow,
)
from datetime import datetime


# --- Building blocks ------------------------------------------------------
class ResearchSource(AppBaseModel):
    url: str
    source_type: str = Field(
        description="e.g. company_website, linkedin, news, crunchbase, gov_record."
    )
    trust_level: int = Field(ge=1, le=5, description="1-5 source trust rating.")
    accessed_date: datetime = Field(default_factory=utcnow)
    key_data_extracted: str = Field(
        description="What this source actually provided."
    )


class Competitor(AppBaseModel):
    name: str
    location: Optional[str] = None
    positioning: Optional[str] = None
    key_differentiator: Optional[str] = None
    strengths: List[str] = Field(default_factory=list, max_length=3)
    weaknesses: List[str] = Field(default_factory=list, max_length=3)
    social_media_presence: Optional[str] = None
    estimated_pricing: Optional[str] = None


class CompanyOverview(AppBaseModel):
    company_name: str
    founding_year: Optional[int] = None
    location: Optional[str] = None
    ceo_founder_name: Optional[str] = None
    core_business: Optional[str] = None
    mission_statement: Optional[str] = None
    target_audience: Optional[str] = None
    website_url: Optional[str] = None
    social_media_handles: Optional[dict] = None


# --- Vertical-specific detail blocks --------------------------------------
class BrandingDetails(AppBaseModel):
    current_brand_positioning: Optional[str] = None
    current_visual_identity: Optional[str] = None
    brand_voice: Optional[str] = None
    brand_pain_points: List[str] = Field(default_factory=list)


class MarketingDetails(AppBaseModel):
    current_marketing_channels: List[str] = Field(default_factory=list)
    lead_generation_methods: List[str] = Field(default_factory=list)
    content_strategy: Optional[str] = None
    estimated_website_traffic: Optional[str] = None
    social_media_followers: Optional[dict] = None
    marketing_pain_points: List[str] = Field(default_factory=list)


class StrategicDetails(AppBaseModel):
    business_model: Optional[str] = None
    estimated_annual_revenue: Optional[str] = None
    growth_rate: Optional[str] = None
    strategic_goals: List[str] = Field(default_factory=list)
    key_partnerships: List[str] = Field(default_factory=list)
    recent_news: List[str] = Field(default_factory=list)
    challenges: List[str] = Field(default_factory=list)


class TechnologyDetails(AppBaseModel):
    website_platform: Optional[str] = None
    crm_system: Optional[str] = None
    automation_tools: List[str] = Field(default_factory=list)
    ai_ml_usage: Optional[str] = None
    technical_pain_points: List[str] = Field(default_factory=list)
    integration_needs: List[str] = Field(default_factory=list)


# --- AI output / persisted document ---------------------------------------
class ResearchReport(MongoBaseModel, ConfidenceMixin):
    """Company research report produced by the Research Agent."""

    lead_id: str
    vertical: ServiceVertical
    executive_summary: str = Field(max_length=800)

    company_overview: CompanyOverview

    # Only the block matching ``vertical`` is expected to be populated.
    branding_details: Optional[BrandingDetails] = None
    marketing_details: Optional[MarketingDetails] = None
    strategic_details: Optional[StrategicDetails] = None
    technology_details: Optional[TechnologyDetails] = None

    competitors: List[Competitor] = Field(default_factory=list, max_length=5)
    key_insights: List[str] = Field(
        default_factory=list,
        description="3-5 actionable insights for Cravent's pitch.",
    )
    recommendations: List[str] = Field(default_factory=list)
    sources: List[ResearchSource] = Field(default_factory=list)

    reviewed_by_human: bool = False
    generated_at: datetime = Field(default_factory=utcnow)

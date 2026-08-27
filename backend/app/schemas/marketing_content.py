"""
Marketing content schemas — output of the Marketing Content Agent (Phase 7).

Mirrors the Communication draft pattern deliberately: an AI output model
(``MarketingContentAIContent``) plus a persisted document
(``MarketingContentDraft``). Content is NEVER auto-published — it always
starts in DRAFT and needs an explicit approve action, same "no auto-send"
principle as email/WhatsApp.

Design note: this does NOT share the ``ApprovalRequest`` queue (approval.py).
That queue's schema is lead-centric (``lead_id``/``lead_name``/``company_name``
are required) because every other approved item is addressed to one specific
lead. Marketing content is addressed to an audience, not a lead — forcing it
into that schema would mean making lead fields optional everywhere else just
for this one case. Simpler: its own ``status`` field + its own approve/reject
methods on the service, same shape as ``CommunicationStatus`` but a separate
concept. Revisit only if the CEO actually needs one unified queue in practice.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Literal, Optional

from pydantic import Field

from app.schemas.common import (
    AppBaseModel,
    ConfidenceMixin,
    MongoBaseModel,
    ServiceVertical,
    utcnow,
)


class ContentPlatform(str, Enum):
    LINKEDIN = "linkedin"
    WEBSITE_BLOG = "website_blog"
    SEO_LANDING = "seo_landing"


class ContentPurpose(str, Enum):
    """Why this piece is being written — steers the agent's angle.

    Maps 1:1 to the 5-pillar content-mix framework (Educational/Behind-the-
    Scenes/Social-Proof/Engagement/Promotional, target ratio roughly
    40/20/15/15/10) so mix tracking can be added later without a schema
    change — see marketing_content_prompts.py.
    """

    THOUGHT_LEADERSHIP = "thought_leadership"  # pillar: educational
    BEHIND_THE_SCENES = "behind_the_scenes"  # pillar: behind-the-scenes
    CASE_STUDY = "case_study"  # pillar: social proof
    SERVICE_AWARENESS = "service_awareness"  # pillar: promotional
    ENGAGEMENT_BAIT = "engagement_bait"  # pillar: engagement; question/poll-style post


class MarketingContentStatus(str, Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"


# --- AI output --------------------------------------------------------------
class MarketingContentAIContent(AppBaseModel, ConfidenceMixin):
    """What the Marketing Content Agent generates."""

    headline: str = Field(description="Hook/title — first line for LinkedIn, H1 for blog.")
    body: str
    hashtags: List[str] = Field(default_factory=list, max_length=8)
    suggested_cta: Optional[str] = None


# --- Persisted document ------------------------------------------------------
class MarketingContentDraft(MongoBaseModel, ConfidenceMixin):
    """Assembled, persisted content draft document."""

    platform: ContentPlatform
    purpose: ContentPurpose
    vertical: ServiceVertical
    topic_hint: Optional[str] = Field(
        default=None, description="Optional steer, e.g. a recent case study or theme."
    )

    headline: str
    body: str
    hashtags: List[str] = Field(default_factory=list)
    suggested_cta: Optional[str] = None

    status: MarketingContentStatus = MarketingContentStatus.DRAFT
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    published_at: Optional[datetime] = None
    # Set once Phase 7.2 (Mixpost) actually publishes this draft.
    external_post_id: Optional[str] = None

    generated_at: datetime = Field(default_factory=utcnow)


# --- Engagement capture (Phase 7.3) -----------------------------------------
class EngagementEventType(str, Enum):
    LIKE = "like"
    COMMENT = "comment"
    SHARE = "share"
    CLICK = "click"
    PROFILE_VISIT = "profile_visit"


class MarketingTouch(MongoBaseModel):
    """One engagement signal against a piece of content, tied to a prospect.

    Feeds the *existing* Phase 2 deterministic scorer as an added signal when
    ``lead_id`` is set (matched by contact info) — not a second, parallel
    scoring system. ``lead_id`` is None until/unless the prospect is matched
    to a known lead.
    """

    content_id: str = Field(description="MarketingContentDraft.id this touch is against.")
    lead_id: Optional[str] = None
    prospect_identifier: str = Field(
        description="Best available identifier before lead matching (e.g. LinkedIn profile URL)."
    )
    event_type: EngagementEventType
    occurred_at: datetime = Field(default_factory=utcnow)
    notes: Optional[str] = None

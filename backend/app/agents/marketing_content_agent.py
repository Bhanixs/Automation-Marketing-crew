"""
Marketing Content Agent (Phase 7.1).

Drafts brand-aligned outbound content (LinkedIn posts, blog posts, SEO
landing copy). Produces content only; publishing is a separate, later step
(Phase 7.2, Mixpost) gated behind human approval - same "no auto-send"
convention as the Communication Agent's emails.
"""

from __future__ import annotations

from typing import Optional

from app.agents.base_agent import BaseAgent
from app.prompts.overrides import get_backstory
from app.prompts.marketing_content_prompts import (
    MARKETING_CONTENT_BACKSTORY,
    MARKETING_CONTENT_GOAL,
    MARKETING_CONTENT_ROLE,
    build_marketing_content_task,
)
from app.schemas.marketing_content import (
    ContentPlatform,
    ContentPurpose,
    MarketingContentAIContent,
)


class MarketingContentAgent(BaseAgent):
    """Drafts Cravent outbound marketing content in the brand voice."""

    name = "marketing_content_agent"
    temperature = 0.5  # slightly higher than email — content benefits from more variety

    @property
    def role(self) -> str:
        return MARKETING_CONTENT_ROLE

    @property
    def goal(self) -> str:
        return MARKETING_CONTENT_GOAL

    @property
    def backstory(self) -> str:
        return get_backstory(self.name, MARKETING_CONTENT_BACKSTORY)

    def draft(
        self,
        platform: ContentPlatform,
        purpose: ContentPurpose,
        vertical: str,
        topic_hint: Optional[str] = None,
    ) -> MarketingContentAIContent:
        """Produce content (blocking; call via a worker thread)."""
        description, expected_output = build_marketing_content_task(
            platform, purpose, vertical, topic_hint
        )
        return self.run_task(
            description=description,
            expected_output=expected_output,
            output_schema=MarketingContentAIContent,
        )

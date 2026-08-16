"""
Communication Agent.

Drafts brand-aligned client emails. Produces the email body only; the service
appends the Cravent signature from config. Slightly higher temperature for
natural phrasing, while the brand-voice rules keep it on-brand.
"""

from __future__ import annotations

from typing import Optional

from app.agents.base_agent import BaseAgent
from app.prompts.overrides import get_backstory
from app.prompts.communication_prompts import (
    COMMUNICATION_BACKSTORY,
    COMMUNICATION_GOAL,
    COMMUNICATION_ROLE,
    build_communication_task,
)
from app.schemas.communication import CommunicationAIContent, EmailType
from app.schemas.lead import Lead


class CommunicationAgent(BaseAgent):
    """Drafts Cravent client emails in the brand voice."""

    name = "communication_agent"
    temperature = 0.4

    @property
    def role(self) -> str:
        return COMMUNICATION_ROLE

    @property
    def goal(self) -> str:
        return COMMUNICATION_GOAL

    @property
    def backstory(self) -> str:
        return get_backstory(self.name, COMMUNICATION_BACKSTORY)

    def draft(
        self,
        lead: Lead,
        email_type: EmailType,
        vertical: str,
        extra_context: Optional[str] = None,
    ) -> CommunicationAIContent:
        """Produce email content (blocking; call via a worker thread)."""
        description, expected_output = build_communication_task(
            lead, email_type, vertical, extra_context
        )
        return self.run_task(
            description=description,
            expected_output=expected_output,
            output_schema=CommunicationAIContent,
        )

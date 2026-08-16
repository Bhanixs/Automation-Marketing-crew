"""
Proposal Agent.

Writes the proposal narrative and selects a predefined package. Pricing figures
and legal clauses are injected by the service afterwards (compliance + accuracy
guarantee). Uses a higher output-token cap because a full 13-section proposal is
long.
"""

from __future__ import annotations

from app.agents.base_agent import BaseAgent
from app.prompts.overrides import get_backstory
from app.prompts.proposal_prompts import (
    PROPOSAL_BACKSTORY,
    PROPOSAL_GOAL,
    PROPOSAL_ROLE,
    build_proposal_task,
)
from app.schemas.common import ServiceVertical
from app.schemas.lead import Lead
from app.schemas.proposal import ProposalAIContent
from app.utils.pricing_packages import PackageCatalogEntry


class ProposalAgent(BaseAgent):
    """Drafts Cravent proposals (narrative + package selection)."""

    name = "proposal_agent"
    temperature = 0.3
    max_output_tokens = 4500  # proposals are long (13 sections)

    @property
    def role(self) -> str:
        return PROPOSAL_ROLE

    @property
    def goal(self) -> str:
        return PROPOSAL_GOAL

    @property
    def backstory(self) -> str:
        return get_backstory(self.name, PROPOSAL_BACKSTORY)

    def draft(
        self,
        lead: Lead,
        vertical: ServiceVertical,
        research_summary: str,
        packages: list[PackageCatalogEntry],
    ) -> ProposalAIContent:
        """Produce proposal content (blocking; call via a worker thread)."""
        description, expected_output = build_proposal_task(
            lead, vertical, research_summary, packages
        )
        return self.run_task(
            description=description,
            expected_output=expected_output,
            output_schema=ProposalAIContent,
        )

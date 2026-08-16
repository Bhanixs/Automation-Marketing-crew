"""
Lead Intelligence Agent.

Wraps the BaseAgent plumbing with the qualification persona and exposes a single
high-level method, ``qualify(lead) -> LeadQualificationResult``. Runs at a low
temperature for consistent, deterministic scoring.
"""

from __future__ import annotations

from app.agents.base_agent import BaseAgent
from app.prompts.overrides import get_backstory
from app.prompts.lead_qualification_prompts import (
    QUALIFICATION_BACKSTORY,
    QUALIFICATION_GOAL,
    QUALIFICATION_ROLE,
    build_qualification_task,
)
from app.schemas.lead import (
    Lead,
    LeadQualificationResult,
    suggested_vertical_for_challenge,
)


class LeadIntelligenceAgent(BaseAgent):
    """Qualifies inbound leads against Cravent's ICP."""

    name = "lead_intelligence_agent"
    temperature = 0.1  # deterministic scoring

    @property
    def role(self) -> str:
        return QUALIFICATION_ROLE

    @property
    def goal(self) -> str:
        return QUALIFICATION_GOAL

    @property
    def backstory(self) -> str:
        return get_backstory(self.name, QUALIFICATION_BACKSTORY)

    def qualify(self, lead: Lead) -> LeadQualificationResult:
        """Run qualification for a single lead (blocking; call via a thread)."""
        suggested = (
            suggested_vertical_for_challenge(lead.interest.growth_challenge)
            if lead.interest and lead.interest.growth_challenge
            else None
        )
        description, expected_output = build_qualification_task(lead, suggested)
        return self.run_task(
            description=description,
            expected_output=expected_output,
            output_schema=LeadQualificationResult,
        )

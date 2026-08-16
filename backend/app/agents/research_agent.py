"""
Research Agent.

Synthesizes a structured ResearchReport from pre-gathered search results
(two-phase design: the service does the searching, the agent does the analysis).
Runs at a moderate temperature — grounded, but able to phrase insights well.
"""

from __future__ import annotations

from app.agents.base_agent import BaseAgent
from app.prompts.overrides import get_backstory
from app.prompts.research_prompts import (
    RESEARCH_BACKSTORY,
    RESEARCH_GOAL,
    RESEARCH_ROLE,
    build_research_task,
)
from app.schemas.common import ServiceVertical
from app.schemas.lead import Lead
from app.schemas.research import ResearchReport


class ResearchAgent(BaseAgent):
    """Turns web-search results into a structured company research report."""

    name = "research_agent"
    temperature = 0.3

    @property
    def role(self) -> str:
        return RESEARCH_ROLE

    @property
    def goal(self) -> str:
        return RESEARCH_GOAL

    @property
    def backstory(self) -> str:
        return get_backstory(self.name, RESEARCH_BACKSTORY)

    def synthesize(
        self, lead: Lead, vertical: ServiceVertical, search_context: str
    ) -> ResearchReport:
        """Produce a ResearchReport (blocking; call via a worker thread)."""
        description, expected_output = build_research_task(lead, vertical, search_context)
        return self.run_task(
            description=description,
            expected_output=expected_output,
            output_schema=ResearchReport,
        )

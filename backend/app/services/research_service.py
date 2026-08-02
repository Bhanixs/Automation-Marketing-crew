"""
Research service — orchestrates company research for a lead.

Flow (two-phase, both blocking calls offloaded to worker threads):
  1. resolve the target vertical (explicit > lead's assigned > qualification),
  2. gather web results via Tavily,
  3. have the Research Agent synthesize a structured ResearchReport,
  4. persist the report + write an audit entry.
"""

from __future__ import annotations

import asyncio
from typing import Optional

from app.agents.research_agent import ResearchAgent
from app.core.exceptions import NotFoundError
from app.core.logging_config import get_logger
from app.database.repositories import (
    ActivityLogRepository,
    LeadRepository,
    ResearchRepository,
)
from app.prompts.research_prompts import vertical_search_queries
from app.schemas.approval import ActivityEventType
from app.schemas.common import ServiceVertical, utcnow
from app.schemas.lead import Lead, suggested_vertical_for_challenge
from app.schemas.research import ResearchReport
from app.utils.web_search import format_results_for_prompt, multi_search

logger = get_logger(__name__)


class ResearchService:
    def __init__(
        self,
        research_repo: Optional[ResearchRepository] = None,
        lead_repo: Optional[LeadRepository] = None,
        activity_repo: Optional[ActivityLogRepository] = None,
    ) -> None:
        self.research_repo = research_repo or ResearchRepository()
        self.lead_repo = lead_repo or LeadRepository()
        self.activity_repo = activity_repo or ActivityLogRepository()
        self.agent = ResearchAgent()

    async def generate_for_lead(
        self, lead_id: str, vertical: Optional[ServiceVertical] = None
    ) -> ResearchReport:
        """Generate and persist a research report for a lead."""
        lead = await self.lead_repo.get(lead_id)
        if lead is None:
            raise NotFoundError(f"Lead '{lead_id}' not found.")

        resolved = self._resolve_vertical(lead, vertical)

        # Phase 1: gather sources (blocking HTTP -> thread).
        search_context = await asyncio.to_thread(self._gather_context, lead, resolved)

        # Phase 2: synthesize the report (blocking LLM -> thread).
        report = await asyncio.to_thread(
            self.agent.synthesize, lead, resolved, search_context
        )

        # Enforce linkage, vertical, and timestamp regardless of model output.
        report.lead_id = lead_id
        report.vertical = resolved
        report.generated_at = utcnow()
        saved = await self.research_repo.create(report)

        await self.activity_repo.log(
            event_type=ActivityEventType.RESEARCH_GENERATED,
            lead_id=lead_id,
            agent_name=self.agent.name,
            input_summary=f"Research {lead.business_info.company_name} ({resolved})",
            output_summary=(
                f"{len(saved.competitors)} competitors, "
                f"{len(saved.key_insights)} insights, "
                f"{len(saved.sources)} sources, confidence={saved.confidence_score}"
            ),
        )
        return saved

    async def get_latest(self, lead_id: str) -> Optional[ResearchReport]:
        return await self.research_repo.get_latest_for_lead(lead_id)

    # --- helpers ---------------------------------------------------------
    def _gather_context(self, lead: Lead, vertical: ServiceVertical) -> str:
        queries = vertical_search_queries(lead, vertical)
        # Keep the footprint small for tight free-tier token budgets.
        results = multi_search(queries, per_query=2)
        logger.info(
            "Research gathered %d sources for %s",
            len(results), lead.business_info.company_name,
        )
        return format_results_for_prompt(results, max_results=6, excerpt_chars=300)

    @staticmethod
    def _resolve_vertical(
        lead: Lead, explicit: Optional[ServiceVertical]
    ) -> ServiceVertical:
        """Pick the vertical: explicit > assigned > qualification > challenge."""
        if explicit is not None:
            return ServiceVertical(explicit)
        if lead.assigned_vertical:
            return ServiceVertical(lead.assigned_vertical)
        if lead.qualification and lead.qualification.recommended_vertical:
            return ServiceVertical(lead.qualification.recommended_vertical)
        if lead.interest and lead.interest.growth_challenge:
            suggested = suggested_vertical_for_challenge(lead.interest.growth_challenge)
            if suggested:
                return suggested
        return ServiceVertical.MARKETING

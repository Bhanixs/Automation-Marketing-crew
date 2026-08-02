"""
Proposal service — assembles a complete, compliant proposal.

Division of responsibility (a core spec requirement):
  * The Proposal Agent writes the narrative + picks a predefined package.
  * THIS service injects the authoritative pricing breakdown (with GST) and the
    mandatory legal clauses, and overwrites the pricing/T&C narrative sections
    with deterministic, correct text. The LLM never decides pricing or legal
    wording.

Flow: resolve vertical -> load latest research -> agent drafts -> resolve
package -> build pricing + clauses -> assemble + number -> persist -> audit.
"""

from __future__ import annotations

import asyncio
from typing import Optional

from app.agents.proposal_agent import ProposalAgent
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging_config import get_logger
from app.database.repositories import (
    ActivityLogRepository,
    LeadRepository,
    ProposalRepository,
    ResearchRepository,
)
from app.schemas.approval import ActivityEventType
from app.schemas.common import ServiceVertical, utcnow
from app.schemas.lead import Lead, suggested_vertical_for_challenge
from app.schemas.proposal import (
    DeliveryTimeline,
    LegalClauses,
    PricingPackage,
    Proposal,
    ProposalAIContent,
    ProposalSection,
    ProposalStatus,
)
from app.schemas.research import ResearchReport
from app.utils.legal_clauses import build_legal_clauses
from app.utils.pricing_packages import (
    build_pricing_package,
    get_package_by_name,
    get_packages_for_vertical,
)

logger = get_logger(__name__)


class ProposalService:
    def __init__(
        self,
        proposal_repo: Optional[ProposalRepository] = None,
        research_repo: Optional[ResearchRepository] = None,
        lead_repo: Optional[LeadRepository] = None,
        activity_repo: Optional[ActivityLogRepository] = None,
    ) -> None:
        self.proposal_repo = proposal_repo or ProposalRepository()
        self.research_repo = research_repo or ResearchRepository()
        self.lead_repo = lead_repo or LeadRepository()
        self.activity_repo = activity_repo or ActivityLogRepository()
        self.agent = ProposalAgent()

    async def generate_for_lead(
        self,
        lead_id: str,
        *,
        vertical: Optional[ServiceVertical] = None,
        base_price_inr: Optional[float] = None,
    ) -> Proposal:
        """Generate, assemble, and persist a proposal draft for a lead."""
        lead = await self.lead_repo.get(lead_id)
        if lead is None:
            raise NotFoundError(f"Lead '{lead_id}' not found.")

        resolved = self._resolve_vertical(lead, vertical)
        packages = get_packages_for_vertical(resolved)
        if not packages:
            raise ValidationError(f"No pricing packages defined for '{resolved}'.")

        report = await self.research_repo.get_latest_for_lead(lead_id)
        research_summary = self._build_research_summary(report)

        # The agent writes the narrative + picks a package (blocking -> thread).
        content: ProposalAIContent = await asyncio.to_thread(
            self.agent.draft, lead, resolved, research_summary, packages
        )

        # Resolve the selected package (fall back to the cheapest if unmatched).
        entry = get_package_by_name(content.selected_package_name)
        if entry is None or entry.vertical != resolved:
            logger.warning(
                "Proposal agent picked unknown package '%s'; falling back to '%s'.",
                content.selected_package_name, packages[0].name,
            )
            entry = packages[0]

        pricing = build_pricing_package(entry, base_price_inr=base_price_inr)
        # Reflect the agent's chosen timeline on the package too.
        pricing.timeline = content.delivery_timeline
        clauses = build_legal_clauses(resolved)

        # Inject authoritative pricing + T&C text into the narrative sections.
        sections = content.sections
        sections.pricing_breakdown.content = self._render_pricing(pricing)
        sections.terms_and_conditions.content = self._render_clauses(clauses)

        proposal = Proposal(
            lead_id=lead_id,
            research_report_id=report.id if report else None,
            proposal_number=await self.proposal_repo.next_proposal_number(),
            vertical=resolved,
            sections=sections,
            pricing_package=pricing,
            legal_clauses=clauses,
            delivery_timeline=content.delivery_timeline,
            roi_metrics=content.roi_metrics,
            mandatory_clauses_included=True,
            status=ProposalStatus.DRAFT,
            confidence_score=content.confidence_score,
            confidence_notes=content.confidence_notes,
            generated_at=utcnow(),
        )
        saved = await self.proposal_repo.create(proposal)

        await self.activity_repo.log(
            event_type=ActivityEventType.PROPOSAL_DRAFTED,
            lead_id=lead_id,
            agent_name=self.agent.name,
            input_summary=f"Proposal for {lead.business_info.company_name} ({resolved})",
            output_summary=(
                f"{saved.proposal_number}: {pricing.package_name}, "
                f"Rs.{pricing.price_inr_incl_gst} incl GST, "
                f"timeline={saved.delivery_timeline}, confidence={saved.confidence_score}"
            ),
        )
        return saved

    async def get_latest(self, lead_id: str) -> Optional[Proposal]:
        results = await self.proposal_repo.list_for_lead(lead_id, limit=1)
        return results[0] if results else None

    # --- helpers ---------------------------------------------------------
    @staticmethod
    def _render_pricing(pkg: PricingPackage) -> str:
        recur = "/month" if pkg.is_recurring_monthly else ""
        return (
            f"Package: {pkg.package_name}\n"
            f"Price (excl. GST): Rs.{pkg.price_inr_excl_gst:,.0f}{recur}\n"
            f"GST ({pkg.gst_percentage:.0f}%): Rs.{pkg.gst_amount:,.0f}\n"
            f"Total (incl. GST): Rs.{pkg.price_inr_incl_gst:,.0f}{recur}\n"
            f"Deliverables: {', '.join(pkg.deliverables)}\n"
            f"Payment terms: 50% advance to begin, 50% on completion."
        )

    @staticmethod
    def _render_clauses(clauses: LegalClauses) -> str:
        parts = [
            f"Validity: {clauses.validity_period}",
            f"Payment: {clauses.payment_terms}",
            f"Confidentiality: {clauses.confidentiality}",
            f"Intellectual Property: {clauses.intellectual_property}",
            f"Termination: {clauses.termination_clause}",
            f"Liability: {clauses.limitation_of_liability}",
            f"Scope changes: {clauses.scope_changes}",
            f"Approval: {clauses.approval_process}",
            f"{clauses.gst_information}",
            f"{clauses.business_registration}",
        ]
        if clauses.industry_specific_clause:
            parts.append(clauses.industry_specific_clause)
        return "\n".join(parts)

    @staticmethod
    def _build_research_summary(report: Optional[ResearchReport]) -> str:
        if report is None:
            return "No prior research report is available for this prospect."
        competitors = ", ".join(c.name for c in report.competitors[:5]) or "none found"
        insights = "; ".join(report.key_insights[:4]) or "none"
        recs = "; ".join(report.recommendations[:3]) or "none"
        return (
            f"Executive summary: {report.executive_summary}\n"
            f"Key insights: {insights}\n"
            f"Competitors: {competitors}\n"
            f"Recommendations: {recs}\n"
            f"Research confidence: {report.confidence_score}"
        )

    @staticmethod
    def _resolve_vertical(
        lead: Lead, explicit: Optional[ServiceVertical]
    ) -> ServiceVertical:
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

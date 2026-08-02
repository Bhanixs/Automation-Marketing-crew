"""
Pipeline service — the end-to-end Cravent AI workflow.

Orchestrates the four agents (via their verified services) in the order from the
spec:

    Lead capture -> Qualification -> Research -> Proposal -> Communication
                 -> submit Proposal + Email to the CEO approval queue

Design choices:
  * Explicit Python orchestration (not one opaque CrewAI crew) so we keep
    two-phase research, deterministic pricing/legal injection, and per-stage
    observability.
  * Resilient: each LLM stage is isolated; a failure (e.g. a rate-limit) is
    recorded and the pipeline continues where it still can. A disqualified lead
    stops early by design.
  * Free-tier friendly: a configurable delay between LLM stages spreads token
    usage under tight per-minute budgets (PIPELINE_STAGE_DELAY_SECONDS).

Returns a structured summary (not persisted) describing every stage outcome and
the ids of all created documents.
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from app.core.config import settings
from app.core.logging_config import get_logger
from app.schemas.common import ServiceVertical
from app.schemas.communication import EmailType
from app.schemas.lead import Lead, LeadCreate, WebsiteLeadForm
from app.services.approval_service import ApprovalService
from app.services.communication_service import CommunicationService
from app.services.lead_service import LeadService
from app.services.proposal_service import ProposalService
from app.services.research_service import ResearchService

logger = get_logger(__name__)

# Which proposal-delivery email fits each vertical.
_VERTICAL_EMAIL: dict[ServiceVertical, EmailType] = {
    ServiceVertical.MARKETING: EmailType.MARKETING_PROPOSAL_DELIVERY,
    ServiceVertical.STRATEGIC: EmailType.STRATEGIC_PARTNERSHIP_PROPOSAL,
    ServiceVertical.BRANDING: EmailType.BRAND_IDENTITY_PROPOSAL,
    ServiceVertical.TECHNOLOGY: EmailType.AI_INTEGRATION_ASSESSMENT,
}


class PipelineService:
    def __init__(self) -> None:
        self.lead_service = LeadService()
        self.research_service = ResearchService()
        self.proposal_service = ProposalService()
        self.communication_service = CommunicationService()
        self.approval_service = ApprovalService()
        self._delay = settings.PIPELINE_STAGE_DELAY_SECONDS

    async def run_from_form(self, form: WebsiteLeadForm) -> dict[str, Any]:
        """Run the full pipeline from a raw website form submission.

        Saves the raw 7-field record to `lead_submissions` (documentation) before
        running the agent pipeline on the derived lead.
        """
        lead = await self.lead_service.capture_website_form(form)
        return await self._run_stages(lead)

    async def run(self, payload: LeadCreate) -> dict[str, Any]:
        """Run the full pipeline for a normalized LeadCreate payload."""
        lead = await self.lead_service.create_and_qualify(payload)
        return await self._run_stages(lead)

    async def _run_stages(self, lead) -> dict[str, Any]:
        """Run qualify-review + research/proposal/comm/approval for a lead."""
        result: dict[str, Any] = {
            "lead_id": None,
            "qualified": False,
            "vertical": None,
            "research_report_id": None,
            "proposal_id": None,
            "communication_id": None,
            "approvals": [],
            "stages": [],
        }

        # --- Stage 1: qualification result (already run on the lead) -------
        result["lead_id"] = lead.id

        qualified = bool(lead.qualification and lead.qualification.is_qualified)
        result["qualified"] = qualified
        result["vertical"] = lead.assigned_vertical
        self._stage(result, "qualification",
                    "success" if lead.qualification else "failed",
                    detail=self._qual_detail(lead))

        if not lead.qualification:
            result["status"] = "stopped_qualification_failed"
            return result
        if not qualified:
            result["status"] = "stopped_disqualified"
            return result

        vertical = ServiceVertical(lead.assigned_vertical) if lead.assigned_vertical \
            else ServiceVertical.MARKETING

        # --- Stage 2: research -------------------------------------------
        await self._pause()
        try:
            report = await self.research_service.generate_for_lead(lead.id, vertical)
            result["research_report_id"] = report.id
            self._stage(result, "research", "success",
                        detail=f"{len(report.sources)} sources, "
                               f"confidence={report.confidence_score}")
        except Exception as exc:  # noqa: BLE001 - continue without research
            logger.warning("Pipeline research stage failed: %s", exc)
            self._stage(result, "research", "failed", detail=str(exc))

        # --- Stage 3: proposal -------------------------------------------
        await self._pause()
        proposal = None
        try:
            proposal = await self.proposal_service.generate_for_lead(
                lead.id, vertical=vertical
            )
            result["proposal_id"] = proposal.id
            self._stage(result, "proposal", "success",
                        detail=f"{proposal.proposal_number}, "
                               f"{proposal.pricing_package.package_name}")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Pipeline proposal stage failed: %s", exc)
            self._stage(result, "proposal", "failed", detail=str(exc))

        # --- Stage 4: communication --------------------------------------
        await self._pause()
        communication = None
        try:
            email_type = _VERTICAL_EMAIL.get(vertical, EmailType.LEAD_FOLLOW_UP)
            communication = await self.communication_service.generate_for_lead(
                lead.id, email_type=email_type, vertical=vertical,
                proposal_id=proposal.id if proposal else None,
            )
            result["communication_id"] = communication.id
            self._stage(result, "communication", "success",
                        detail=communication.subject_line)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Pipeline communication stage failed: %s", exc)
            self._stage(result, "communication", "failed", detail=str(exc))

        # --- Stage 5: submit for CEO approval (no LLM) -------------------
        if proposal is not None:
            req = await self.approval_service.submit_proposal(proposal.id)
            result["approvals"].append({"type": "proposal", "approval_id": req.id,
                                        "sla_hours": req.sla_hours})
        if communication is not None:
            req = await self.approval_service.submit_communication(communication.id)
            result["approvals"].append({"type": "communication_draft",
                                        "approval_id": req.id, "sla_hours": req.sla_hours})
        self._stage(result, "approval_submission", "success",
                    detail=f"{len(result['approvals'])} item(s) queued")

        result["status"] = "completed"
        return result

    # --- helpers ---------------------------------------------------------
    async def _pause(self) -> None:
        if self._delay > 0:
            await asyncio.sleep(self._delay)

    @staticmethod
    def _stage(result: dict, name: str, status: str, detail: str = "") -> None:
        result["stages"].append({"stage": name, "status": status, "detail": detail})

    @staticmethod
    def _qual_detail(lead: Lead) -> str:
        q = lead.qualification
        if not q:
            return "qualification did not complete"
        return (f"qualified={q.is_qualified}, priority={q.priority}, "
                f"vertical={q.recommended_vertical}, icp={q.icp_match_score}")

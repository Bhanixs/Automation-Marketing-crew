"""
Lead service — business logic for capturing and qualifying leads.

Orchestrates the repositories and the Lead Intelligence Agent:
  1. normalize + persist the incoming lead,
  2. run qualification (the blocking CrewAI call is offloaded to a worker thread
     so the async event loop is never blocked),
  3. persist the qualification + derived priority/vertical/status,
  4. write audit-trail entries at each step.

If qualification fails, the lead is still saved (status NEW) so no inbound lead
is ever lost — the failure is logged for retry.
"""

from __future__ import annotations

import asyncio
from typing import Optional

from app.agents.lead_intelligence_agent import LeadIntelligenceAgent
from app.core.exceptions import AgentError, NotFoundError, ValidationError
from app.core.logging_config import get_logger
from app.database.repositories import (
    ActivityLogRepository,
    LeadRepository,
    LeadSubmissionRepository,
)
from app.schemas.approval import ActivityEventType
from app.schemas.lead import (
    Lead,
    LeadCreate,
    LeadSource,
    LeadStatus,
    LeadSubmission,
    WebsiteLeadForm,
)
from app.services.twenty_sync_service import sync_lead as sync_lead_to_twenty
from app.utils.lead_scoring import compute_lead_score
from app.utils.lead_status_transitions import is_valid_transition
from app.utils.validators import normalize_indian_phone, truncate

logger = get_logger(__name__)


class LeadService:
    """Capture + qualify leads."""

    def __init__(
        self,
        lead_repo: Optional[LeadRepository] = None,
        activity_repo: Optional[ActivityLogRepository] = None,
        submission_repo: Optional[LeadSubmissionRepository] = None,
    ) -> None:
        self.lead_repo = lead_repo or LeadRepository()
        self.activity_repo = activity_repo or ActivityLogRepository()
        self.submission_repo = submission_repo or LeadSubmissionRepository()
        self.agent = LeadIntelligenceAgent()

    async def capture_website_form(self, form: WebsiteLeadForm) -> Lead:
        """Persist the raw submission, then create + qualify the working lead.

        Writes the exact 7 form fields to the `lead_submissions` collection (an
        immutable documentation record), creates the derived Lead in `leads`
        (which the agents work on), and links the two.
        """
        submission = await self.submission_repo.create(
            LeadSubmission(**form.model_dump())
        )
        lead = await self.create_and_qualify(form.to_lead_create())
        await self.submission_repo.link_lead(submission.id, lead.id)
        return lead

    async def create_and_qualify(self, payload: LeadCreate) -> Lead:
        """Persist a lead and run AI qualification on it."""
        lead = self._build_lead(payload)
        saved = await self.lead_repo.create(lead)

        await self.activity_repo.log(
            event_type=ActivityEventType.LEAD_CREATED,
            lead_id=saved.id,
            input_summary=f"{saved.business_info.company_name} via {saved.lead_source}",
            output_summary=f"Lead created with id {saved.id}",
        )

        return await self._qualify(saved)

    async def requalify(self, lead: Lead) -> Lead:
        """Re-run qualification on an already-persisted lead (e.g. a WhatsApp
        lead whose description was just updated by a free-text reply).
        """
        return await self._qualify(lead)

    async def _qualify(self, lead: Lead) -> Lead:
        """Run qualification (in a thread) and persist the result."""
        try:
            # CrewAI kickoff is synchronous/blocking -> run off the event loop.
            qualification = await asyncio.to_thread(self.agent.qualify, lead)
        except AgentError as exc:
            logger.error("Qualification failed for lead %s: %s", lead.id, exc)
            await self.activity_repo.log(
                event_type=ActivityEventType.ERROR,
                lead_id=lead.id,
                agent_name=self.agent.name,
                input_summary=f"Qualify {lead.business_info.company_name}",
                output_summary="Qualification failed",
                status="failure",
                error_message=str(exc),
            )
            # Lead remains saved (status NEW) for later retry.
            return lead

        # The LLM's vertical/reasoning/qualified-decision stand; icp_match_score
        # and priority are overwritten with the deterministic formula so the
        # same lead always scores the same way (see utils/lead_scoring.py).
        qualification.icp_match_score, qualification.priority = compute_lead_score(lead)

        updated = await self.lead_repo.set_qualification(lead.id, qualification)

        event = (
            ActivityEventType.LEAD_QUALIFIED
            if qualification.is_qualified
            else ActivityEventType.LEAD_DISQUALIFIED
        )
        await self.activity_repo.log(
            event_type=event,
            lead_id=lead.id,
            agent_name=self.agent.name,
            input_summary=f"Qualify {lead.business_info.company_name}",
            output_summary=truncate(
                f"qualified={qualification.is_qualified}, "
                f"priority={qualification.priority}, "
                f"vertical={qualification.recommended_vertical}, "
                f"icp={qualification.icp_match_score} :: "
                f"{qualification.qualification_notes}"
            ),
        )
        result = updated or lead
        await sync_lead_to_twenty(result, lead_repo=self.lead_repo)
        return result

    async def bulk_create_and_qualify(self, payloads: list[LeadCreate]) -> list[Lead]:
        """Create + qualify a batch of leads sequentially (one at a time).

        Sequential on purpose: each qualification is a real LLM call, and
        running them concurrently would blow through free-tier per-minute
        token budgets. Callers should keep batches to a reasonable size.
        """
        results: list[Lead] = []
        for payload in payloads:
            results.append(await self.create_and_qualify(payload))
        return results

    async def get(self, lead_id: str) -> Optional[Lead]:
        return await self.lead_repo.get(lead_id)

    async def update_status(
        self,
        lead_id: str,
        new_status: LeadStatus,
        *,
        actioned_by: str,
        notes: Optional[str] = None,
    ) -> Lead:
        """Manually move a lead to a new status, enforcing the state machine.

        Raises NotFoundError if the lead doesn't exist, ValidationError if the
        transition isn't legal from the lead's current status.
        """
        lead = await self.lead_repo.get(lead_id)
        if lead is None:
            raise NotFoundError(f"Lead '{lead_id}' not found.")

        if not is_valid_transition(lead.status, new_status):
            raise ValidationError(
                f"Cannot move lead from '{lead.status}' to '{new_status}'."
            )

        updated = await self.lead_repo.update_status(lead_id, new_status)

        old_value = lead.status.value if isinstance(lead.status, LeadStatus) else lead.status
        new_value = new_status.value if isinstance(new_status, LeadStatus) else new_status
        await self.activity_repo.log(
            event_type=ActivityEventType.STATUS_CHANGED,
            lead_id=lead_id,
            input_summary=f"{old_value} -> {new_value}" + (f" ({notes})" if notes else ""),
            output_summary=f"Status changed by {actioned_by}",
        )
        result = updated or lead
        await sync_lead_to_twenty(result, lead_repo=self.lead_repo)
        return result

    async def list(
        self,
        *,
        status: Optional[LeadStatus] = None,
        source: Optional[LeadSource] = None,
        limit: int = 50,
    ) -> list[Lead]:
        """List leads, optionally filtered by status and/or source.

        Filtering by source (e.g. website_form) lets the dashboard show only
        real website leads, separate from manually-created/test leads.
        """
        filter_: dict = {}
        if status is not None:
            filter_["status"] = status.value if isinstance(status, LeadStatus) else status
        if source is not None:
            filter_["lead_source"] = source.value if isinstance(source, LeadSource) else source
        return await self.lead_repo.list(filter_ or None, limit=limit)

    # --- helpers ---------------------------------------------------------
    @staticmethod
    def _build_lead(payload: LeadCreate) -> Lead:
        """Convert the API input into a Lead, normalizing phone numbers."""
        data = payload.model_dump()
        contact = data.get("contact_info", {})
        if contact.get("phone"):
            contact["phone"] = normalize_indian_phone(contact["phone"])
        if contact.get("whatsapp_number"):
            contact["whatsapp_number"] = normalize_indian_phone(contact["whatsapp_number"])
        return Lead(**data)

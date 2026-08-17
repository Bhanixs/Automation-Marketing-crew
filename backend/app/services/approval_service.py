"""
Approval service — the mandatory human (CEO) gate.

Nothing client-facing is sent without an approval action here. Proposals and
communication drafts are *submitted* for approval (which computes an SLA
deadline per the requirements), then the CEO *approves* or *rejects*. Approval
cascades status changes to the underlying document and the lead, and everything
is audit-logged.

SLA rules (from the requirements doc):
  * Proposals:  <=Rs.50,000 -> 2h;  Rs.50k-1.5L -> 4h;  >=Rs.1.5L -> 24h.
  * Emails:     proposal/partnership delivery -> 4h; reports/nurture -> 24h;
                meeting confirmation -> 1h; everything else -> 2h.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Optional

from app.core.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging_config import get_logger
from app.database.repositories import (
    ActivityLogRepository,
    ApprovalRepository,
    CommunicationRepository,
    LeadRepository,
    ProposalRepository,
    WhatsAppDraftRepository,
)
from app.schemas.approval import ActivityEventType, ApprovalRequest, ApprovalStatus
from app.schemas.common import utcnow
from app.schemas.communication import CommunicationStatus, EmailType
from app.schemas.lead import LeadStatus
from app.schemas.proposal import ProposalStatus
from app.schemas.whatsapp_draft import WhatsAppMessageStatus

logger = get_logger(__name__)

_EMAIL_SLA_HOURS: dict[EmailType, int] = {
    EmailType.MARKETING_PROPOSAL_DELIVERY: 4,
    EmailType.STRATEGIC_PARTNERSHIP_PROPOSAL: 4,
    EmailType.BRAND_IDENTITY_PROPOSAL: 4,
    EmailType.WEEKLY_PERFORMANCE_REPORT: 24,
    EmailType.MEETING_CONFIRMATION: 1,
}


class ApprovalService:
    def __init__(
        self,
        approval_repo: Optional[ApprovalRepository] = None,
        proposal_repo: Optional[ProposalRepository] = None,
        comm_repo: Optional[CommunicationRepository] = None,
        whatsapp_repo: Optional[WhatsAppDraftRepository] = None,
        lead_repo: Optional[LeadRepository] = None,
        activity_repo: Optional[ActivityLogRepository] = None,
    ) -> None:
        self.approval_repo = approval_repo or ApprovalRepository()
        self.proposal_repo = proposal_repo or ProposalRepository()
        self.comm_repo = comm_repo or CommunicationRepository()
        self.whatsapp_repo = whatsapp_repo or WhatsAppDraftRepository()
        self.lead_repo = lead_repo or LeadRepository()
        self.activity_repo = activity_repo or ActivityLogRepository()

    # --- submission ------------------------------------------------------
    async def submit_proposal(self, proposal_id: str) -> ApprovalRequest:
        proposal = await self.proposal_repo.get(proposal_id)
        if proposal is None:
            raise NotFoundError(f"Proposal '{proposal_id}' not found.")

        existing = await self.approval_repo.get_for_reference("proposal", proposal_id)
        if existing and existing.status == ApprovalStatus.PENDING.value:
            return existing

        lead = await self.lead_repo.get(proposal.lead_id)
        sla_hours = self._proposal_sla_hours(proposal.pricing_package.price_inr_excl_gst)
        request = await self._create_request(
            reference_type="proposal",
            reference_id=proposal_id,
            lead_id=proposal.lead_id,
            lead_name=lead.contact_info.full_name if lead else "Unknown",
            company_name=lead.business_info.company_name if lead else "Unknown",
            vertical=str(proposal.vertical),
            summary=(
                f"Proposal {proposal.proposal_number}: "
                f"{proposal.pricing_package.package_name} "
                f"(Rs.{proposal.pricing_package.price_inr_incl_gst:,.0f} incl GST)"
            ),
            sla_hours=sla_hours,
        )
        await self.proposal_repo.update_status(proposal_id, ProposalStatus.PENDING_APPROVAL)
        return request

    async def submit_communication(self, draft_id: str) -> ApprovalRequest:
        draft = await self.comm_repo.get(draft_id)
        if draft is None:
            raise NotFoundError(f"Communication draft '{draft_id}' not found.")

        existing = await self.approval_repo.get_for_reference("communication_draft", draft_id)
        if existing and existing.status == ApprovalStatus.PENDING.value:
            return existing

        lead = await self.lead_repo.get(draft.lead_id)
        sla_hours = _EMAIL_SLA_HOURS.get(EmailType(draft.email_type), 2)
        request = await self._create_request(
            reference_type="communication_draft",
            reference_id=draft_id,
            lead_id=draft.lead_id,
            lead_name=lead.contact_info.full_name if lead else "Unknown",
            company_name=lead.business_info.company_name if lead else "Unknown",
            vertical=str(draft.vertical),
            summary=f"Email ({draft.email_type}): {draft.subject_line}",
            sla_hours=sla_hours,
        )
        await self.comm_repo.update_status(draft_id, CommunicationStatus.PENDING_APPROVAL)
        return request

    async def submit_whatsapp_message(self, draft_id: str) -> ApprovalRequest:
        draft = await self.whatsapp_repo.get(draft_id)
        if draft is None:
            raise NotFoundError(f"WhatsApp draft '{draft_id}' not found.")

        existing = await self.approval_repo.get_for_reference("whatsapp_draft", draft_id)
        if existing and existing.status == ApprovalStatus.PENDING.value:
            return existing

        lead = await self.lead_repo.get(draft.lead_id)
        request = await self._create_request(
            reference_type="whatsapp_draft",
            reference_id=draft_id,
            lead_id=draft.lead_id,
            lead_name=lead.contact_info.full_name if lead else "Unknown",
            company_name=lead.business_info.company_name if lead else "Unknown",
            vertical=str(lead.assigned_vertical) if lead and lead.assigned_vertical else "unknown",
            summary=f"WhatsApp ({draft.purpose}): {draft.body[:80]}",
            sla_hours=1,  # WhatsApp replies are time-sensitive, same-session expectations
        )
        await self.whatsapp_repo.update_status(draft_id, WhatsAppMessageStatus.PENDING_APPROVAL)
        return request

    # --- queue -----------------------------------------------------------
    async def list_pending(self, *, limit: int = 100) -> list[ApprovalRequest]:
        return await self.approval_repo.list_pending(limit=limit)

    async def get(self, approval_id: str) -> Optional[ApprovalRequest]:
        return await self.approval_repo.get(approval_id)

    # --- decisions -------------------------------------------------------
    async def approve(
        self,
        approval_id: str,
        *,
        actioned_by: str,
        notes: Optional[str] = None,
        edited_content: Optional[dict] = None,
    ) -> ApprovalRequest:
        approval = await self._pending_or_raise(approval_id)
        now = utcnow()
        status = (
            ApprovalStatus.EDITED_AND_APPROVED
            if edited_content
            else ApprovalStatus.APPROVED
        )
        updated = await self.approval_repo.update(
            approval_id,
            {
                "status": status.value,
                "actioned_at": now,
                "actioned_by": actioned_by,
                "action_notes": notes,
                "edited_content": edited_content,
            },
        )

        # Cascade to the underlying document (+ lead) and audit.
        if approval.reference_type == "proposal":
            await self.proposal_repo.update_status(
                approval.reference_id, ProposalStatus.APPROVED,
                approved_by=actioned_by, approved_at=now,
            )
            await self.lead_repo.update_status(approval.lead_id, LeadStatus.PROPOSAL_SENT)
        elif approval.reference_type == "whatsapp_draft":
            await self.whatsapp_repo.update_status(
                approval.reference_id, WhatsAppMessageStatus.APPROVED,
                approved_by=actioned_by, approved_at=now,
            )
        else:
            await self.comm_repo.update_status(
                approval.reference_id, CommunicationStatus.APPROVED,
                approved_by=actioned_by, approved_at=now,
            )

        await self.activity_repo.log(
            event_type=ActivityEventType.APPROVED,
            lead_id=approval.lead_id,
            input_summary=f"{approval.reference_type} {approval.reference_id}",
            output_summary=f"Approved by {actioned_by}"
            + (f" (edited): {notes}" if edited_content else (f": {notes}" if notes else "")),
        )

        # Approving an email = permission to send. Auto-send if enabled; never
        # let a send failure undo the approval (it stays approved for retry).
        if (
            approval.reference_type == "communication_draft"
            and settings.EMAIL_SENDING_ENABLED
        ):
            from app.services.communication_service import CommunicationService
            try:
                await CommunicationService().send_draft(approval.reference_id)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Auto-send failed for %s: %s", approval.reference_id, exc)

        # Same pattern as email: approving a WhatsApp draft = permission to
        # send. Auto-send if enabled; a send failure never undoes the
        # approval (draft stays 'approved' for retry).
        if approval.reference_type == "whatsapp_draft" and settings.WHATSAPP_SENDING_ENABLED:
            from app.utils.whatsapp_client import send_whatsapp_text
            try:
                draft = await self.whatsapp_repo.get(approval.reference_id)
                if draft is not None:
                    send_whatsapp_text(to_number=draft.to_number.lstrip("+"), body=draft.body)
                    await self.whatsapp_repo.update_status(
                        approval.reference_id, WhatsAppMessageStatus.SENT,
                    )
                    await self.activity_repo.log(
                        event_type=ActivityEventType.WHATSAPP_SENT, lead_id=approval.lead_id,
                        input_summary=f"whatsapp_draft {approval.reference_id}",
                        output_summary=f"Sent to {draft.to_number}",
                    )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Auto-send failed for whatsapp_draft %s: %s", approval.reference_id, exc)

        return updated

    async def reject(
        self, approval_id: str, *, actioned_by: str, reason: str
    ) -> ApprovalRequest:
        approval = await self._pending_or_raise(approval_id)
        now = utcnow()
        updated = await self.approval_repo.update(
            approval_id,
            {
                "status": ApprovalStatus.REJECTED.value,
                "actioned_at": now,
                "actioned_by": actioned_by,
                "action_notes": reason,
            },
        )

        if approval.reference_type == "proposal":
            await self.proposal_repo.update_status(
                approval.reference_id, ProposalStatus.REJECTED, rejection_reason=reason
            )
        elif approval.reference_type == "whatsapp_draft":
            await self.whatsapp_repo.update_status(
                approval.reference_id, WhatsAppMessageStatus.REJECTED, rejection_reason=reason
            )
        else:
            await self.comm_repo.update_status(
                approval.reference_id, CommunicationStatus.REJECTED, rejection_reason=reason
            )

        await self.activity_repo.log(
            event_type=ActivityEventType.REJECTED,
            lead_id=approval.lead_id,
            input_summary=f"{approval.reference_type} {approval.reference_id}",
            output_summary=f"Rejected by {actioned_by}: {reason}",
        )
        return updated

    # --- helpers ---------------------------------------------------------
    async def _create_request(self, **kwargs) -> ApprovalRequest:
        sla_hours = kwargs["sla_hours"]
        request = ApprovalRequest(
            sla_deadline=utcnow() + timedelta(hours=sla_hours), **kwargs
        )
        saved = await self.approval_repo.create(request)
        await self.activity_repo.log(
            event_type=ActivityEventType.APPROVAL_REQUESTED,
            lead_id=saved.lead_id,
            input_summary=f"{saved.reference_type} {saved.reference_id}",
            output_summary=f"Approval requested (SLA {sla_hours}h): {saved.summary}",
        )
        return saved

    async def _pending_or_raise(self, approval_id: str) -> ApprovalRequest:
        approval = await self.approval_repo.get(approval_id)
        if approval is None:
            raise NotFoundError(f"Approval request '{approval_id}' not found.")
        if approval.status != ApprovalStatus.PENDING.value:
            raise ValidationError(
                f"Approval '{approval_id}' is already '{approval.status}'."
            )
        return approval

    @staticmethod
    def _proposal_sla_hours(price_excl_gst: float) -> int:
        if price_excl_gst <= 50_000:
            return 2
        if price_excl_gst < 150_000:
            return 4
        return 24

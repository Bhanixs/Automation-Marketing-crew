"""
Communication service — drafts client emails for a lead.

The agent writes the body; this service attaches the Cravent signature from
configuration, links any referenced proposal, persists the draft (status DRAFT —
never auto-sent), and writes an audit entry. Sending is gated behind CEO
approval (STEP 10).
"""

from __future__ import annotations

import asyncio
from typing import Optional

from app.agents.communication_agent import CommunicationAgent
from app.core.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging_config import get_logger
from app.services.email_sender import send_email
from app.database.repositories import (
    ActivityLogRepository,
    CommunicationRepository,
    LeadRepository,
    ProposalRepository,
)
from app.schemas.approval import ActivityEventType
from app.schemas.common import ServiceVertical, utcnow
from app.schemas.communication import (
    CommunicationAIContent,
    CommunicationDraft,
    CommunicationStatus,
    EmailSignature,
    EmailType,
)
from app.schemas.lead import Lead, suggested_vertical_for_challenge
from app.utils.response_time import record_first_draft_response_time

logger = get_logger(__name__)


class CommunicationService:
    def __init__(
        self,
        comm_repo: Optional[CommunicationRepository] = None,
        lead_repo: Optional[LeadRepository] = None,
        proposal_repo: Optional[ProposalRepository] = None,
        activity_repo: Optional[ActivityLogRepository] = None,
    ) -> None:
        self.comm_repo = comm_repo or CommunicationRepository()
        self.lead_repo = lead_repo or LeadRepository()
        self.proposal_repo = proposal_repo or ProposalRepository()
        self.activity_repo = activity_repo or ActivityLogRepository()
        self.agent = CommunicationAgent()

    async def generate_for_lead(
        self,
        lead_id: str,
        *,
        email_type: EmailType = EmailType.LEAD_FOLLOW_UP,
        vertical: Optional[ServiceVertical] = None,
        proposal_id: Optional[str] = None,
    ) -> CommunicationDraft:
        """Generate and persist an email draft for a lead."""
        lead = await self.lead_repo.get(lead_id)
        if lead is None:
            raise NotFoundError(f"Lead '{lead_id}' not found.")

        resolved = self._resolve_vertical(lead, vertical)
        extra_context, linked_proposal_id = await self._proposal_context(
            lead_id, proposal_id
        )

        content: CommunicationAIContent = await asyncio.to_thread(
            self.agent.draft, lead, email_type, resolved, extra_context
        )

        draft = CommunicationDraft(
            lead_id=lead_id,
            proposal_id=linked_proposal_id,
            email_type=email_type,
            vertical=resolved,
            subject_line=content.subject_line,
            greeting=content.greeting,
            body_sections=content.body_sections,
            call_to_action=content.call_to_action,
            signature=self._signature(),
            tone_used=content.tone_used,
            status=CommunicationStatus.DRAFT,
            confidence_score=content.confidence_score,
            confidence_notes=content.confidence_notes,
            generated_at=utcnow(),
        )
        saved = await self.comm_repo.create(draft)

        await self.activity_repo.log(
            event_type=ActivityEventType.COMMUNICATION_DRAFTED,
            lead_id=lead_id,
            agent_name=self.agent.name,
            input_summary=f"{email_type} for {lead.business_info.company_name}",
            output_summary=(
                f"subject='{saved.subject_line}', tone={saved.tone_used}, "
                f"confidence={saved.confidence_score}"
            ),
        )
        await record_first_draft_response_time(
            lead, lead_repo=self.lead_repo, activity_repo=self.activity_repo
        )
        return saved

    async def get_latest(self, lead_id: str) -> Optional[CommunicationDraft]:
        results = await self.comm_repo.list_for_lead(lead_id, limit=1)
        return results[0] if results else None

    # --- sending ---------------------------------------------------------
    async def send_draft(self, draft_id: str) -> CommunicationDraft:
        """Send an APPROVED email draft to the lead and mark it SENT.

        Guardrails: only approved drafts can be sent, and sending must be
        enabled (settings.EMAIL_SENDING_ENABLED). Raises clear errors otherwise.
        """
        draft = await self.comm_repo.get(draft_id)
        if draft is None:
            raise NotFoundError(f"Communication draft '{draft_id}' not found.")
        if draft.status not in (CommunicationStatus.APPROVED.value, "approved"):
            raise ValidationError(
                f"Only APPROVED emails can be sent (current status: '{draft.status}')."
            )
        if not settings.EMAIL_SENDING_ENABLED:
            raise ValidationError(
                "Email sending is disabled. Set EMAIL_SENDING_ENABLED=true in .env."
            )

        lead = await self.lead_repo.get(draft.lead_id)
        recipient = lead.contact_info.email if lead else None
        if not recipient:
            raise ValidationError("The lead has no email address to send to.")

        subject, text_body, html_body = self._render_email(draft)
        await asyncio.to_thread(
            send_email, to_address=recipient, subject=subject,
            text_body=text_body, html_body=html_body,
        )

        updated = await self.comm_repo.update_status(draft_id, CommunicationStatus.SENT)
        await self.activity_repo.log(
            event_type=ActivityEventType.EMAIL_SENT,
            lead_id=draft.lead_id,
            input_summary=f"Email '{subject}'",
            output_summary=f"Sent to {recipient} from {settings.email_from}",
        )
        return updated or draft

    async def send_latest_for_lead(self, lead_id: str) -> CommunicationDraft:
        """Send the most recent approved draft for a lead (manual/retry path)."""
        latest = await self.get_latest(lead_id)
        if latest is None:
            raise NotFoundError(f"No communication draft found for lead '{lead_id}'.")
        return await self.send_draft(latest.id)

    def _render_email(self, draft: CommunicationDraft) -> tuple[str, str, str]:
        """Render a draft into (subject, plain_text, html)."""
        sig = draft.signature
        sig_lines = [sig.name, f"{sig.title}, {sig.company}", sig.location]
        if sig.whatsapp:
            sig_lines.append(f"WhatsApp: {sig.whatsapp}")
        sig_lines.append(sig.website)

        # Plain text
        body_paras = [s.content for s in draft.body_sections]
        text = "\n\n".join(
            [draft.greeting, *body_paras, draft.call_to_action, "", *sig_lines]
        )

        # HTML
        html_paras = "".join(f"<p>{s.content}</p>" for s in draft.body_sections)
        html_sig = "<br>".join(sig_lines)
        html = (
            f"<div style=\"font-family:Arial,sans-serif;font-size:14px;color:#1e293b\">"
            f"<p>{draft.greeting}</p>"
            f"{html_paras}"
            f"<p><strong>{draft.call_to_action}</strong></p>"
            f"<p style=\"margin-top:24px\">{html_sig}</p>"
            f"</div>"
        )
        return draft.subject_line, text, html

    # --- helpers ---------------------------------------------------------
    @staticmethod
    def _signature() -> EmailSignature:
        return EmailSignature(
            name=settings.CEO_NAME,
            company=settings.COMPANY_NAME,
            location=settings.COMPANY_LOCATION,
            whatsapp=settings.CEO_WHATSAPP,
            website=settings.COMPANY_WEBSITE,
        )

    async def _proposal_context(
        self, lead_id: str, proposal_id: Optional[str]
    ) -> tuple[Optional[str], Optional[str]]:
        """Return (context_text, proposal_id) when a proposal should be referenced.

        Pricing/legal details are deliberately NOT included in the email body —
        only a note that a proposal is attached, plus its number for reference.
        """
        proposal = None
        if proposal_id:
            proposal = await self.proposal_repo.get(proposal_id)
        else:
            results = await self.proposal_repo.list_for_lead(lead_id, limit=1)
            proposal = results[0] if results else None

        if proposal is None:
            return None, None

        context = (
            f"A proposal ({proposal.proposal_number}) for the "
            f"{proposal.pricing_package.package_name} package is attached. "
            f"Reference it in the email but do NOT restate pricing or terms."
        )
        return context, proposal.id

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

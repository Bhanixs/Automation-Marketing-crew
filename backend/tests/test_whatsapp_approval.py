"""
Phase 4.2: WhatsApp outbound drafts go through the same CEO-approval queue
email drafts use. Mocks all repositories — no real DB, no real send.
"""

from __future__ import annotations

from unittest.mock import ANY, AsyncMock, patch

import pytest

from app.schemas.approval import ApprovalRequest, ApprovalStatus
from app.schemas.common import utcnow
from app.schemas.lead import BusinessInfo, ContactInfo, Lead, LeadSource
from app.schemas.whatsapp_draft import WhatsAppDraft, WhatsAppMessageStatus
from app.services.approval_service import ApprovalService


def _lead(**overrides) -> Lead:
    defaults = dict(
        id="lead123",
        contact_info=ContactInfo(full_name="Priya Sharma", phone="+918073946496", whatsapp_number="+918073946496"),
        business_info=BusinessInfo(company_name="Priya's Bakery"),
        lead_source=LeadSource.WHATSAPP,
    )
    defaults.update(overrides)
    return Lead(**defaults)


def _draft(**overrides) -> WhatsAppDraft:
    defaults = dict(
        id="draft1", lead_id="lead123", to_number="+918073946496",
        purpose="warm_funnel_followup", body="Thanks! Our team will follow up shortly.",
    )
    defaults.update(overrides)
    return WhatsAppDraft(**defaults)


def _pending_approval(**overrides) -> ApprovalRequest:
    from datetime import timedelta
    defaults = dict(
        id="appr1", reference_type="whatsapp_draft", reference_id="draft1",
        lead_id="lead123", lead_name="Priya Sharma", company_name="Priya's Bakery",
        vertical="marketing", summary="WhatsApp: Thanks!",
        sla_hours=1, sla_deadline=utcnow() + timedelta(hours=1),
    )
    defaults.update(overrides)
    return ApprovalRequest(**defaults)


async def test_submit_whatsapp_message_creates_pending_approval():
    whatsapp_repo, approval_repo, lead_repo, activity_repo = AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock()
    whatsapp_repo.get.return_value = _draft()
    approval_repo.get_for_reference.return_value = None
    lead_repo.get.return_value = _lead()
    approval_repo.create.side_effect = lambda req: req  # echo back what was built

    service = ApprovalService(
        whatsapp_repo=whatsapp_repo, approval_repo=approval_repo,
        proposal_repo=AsyncMock(), comm_repo=AsyncMock(),
        lead_repo=lead_repo, activity_repo=activity_repo,
    )
    request = await service.submit_whatsapp_message("draft1")

    assert request.reference_type == "whatsapp_draft"
    assert request.reference_id == "draft1"
    assert request.sla_hours == 1
    whatsapp_repo.update_status.assert_awaited_once_with("draft1", WhatsAppMessageStatus.PENDING_APPROVAL)


async def test_approving_whatsapp_draft_sends_when_enabled():
    whatsapp_repo, approval_repo, lead_repo, activity_repo = AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock()
    approval_repo.get.return_value = _pending_approval()
    approval_repo.update.return_value = _pending_approval(status=ApprovalStatus.APPROVED)
    whatsapp_repo.get.return_value = _draft()

    service = ApprovalService(
        whatsapp_repo=whatsapp_repo, approval_repo=approval_repo,
        proposal_repo=AsyncMock(), comm_repo=AsyncMock(),
        lead_repo=lead_repo, activity_repo=activity_repo,
    )
    with (
        patch("app.services.approval_service.settings.WHATSAPP_SENDING_ENABLED", True),
        patch("app.utils.whatsapp_client.send_whatsapp_text") as send_mock,
    ):
        await service.approve("appr1", actioned_by="CEO")

    send_mock.assert_called_once()
    whatsapp_repo.update_status.assert_any_call(
        "draft1", WhatsAppMessageStatus.APPROVED, approved_by="CEO", approved_at=ANY
    )
    whatsapp_repo.update_status.assert_any_call("draft1", WhatsAppMessageStatus.SENT)


async def test_approving_whatsapp_draft_does_not_send_when_disabled():
    whatsapp_repo, approval_repo, lead_repo, activity_repo = AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock()
    approval_repo.get.return_value = _pending_approval()
    approval_repo.update.return_value = _pending_approval(status=ApprovalStatus.APPROVED)
    whatsapp_repo.get.return_value = _draft()

    service = ApprovalService(
        whatsapp_repo=whatsapp_repo, approval_repo=approval_repo,
        proposal_repo=AsyncMock(), comm_repo=AsyncMock(),
        lead_repo=lead_repo, activity_repo=activity_repo,
    )
    with (
        patch("app.services.approval_service.settings.WHATSAPP_SENDING_ENABLED", False),
        patch("app.utils.whatsapp_client.send_whatsapp_text") as send_mock,
    ):
        await service.approve("appr1", actioned_by="CEO")

    send_mock.assert_not_called()


async def test_rejecting_whatsapp_draft_marks_rejected():
    whatsapp_repo, approval_repo, lead_repo, activity_repo = AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock()
    approval_repo.get.return_value = _pending_approval()
    approval_repo.update.return_value = _pending_approval(status=ApprovalStatus.REJECTED)

    service = ApprovalService(
        whatsapp_repo=whatsapp_repo, approval_repo=approval_repo,
        proposal_repo=AsyncMock(), comm_repo=AsyncMock(),
        lead_repo=lead_repo, activity_repo=activity_repo,
    )
    await service.reject("appr1", actioned_by="CEO", reason="not a fit")

    whatsapp_repo.update_status.assert_awaited_once_with(
        "draft1", WhatsAppMessageStatus.REJECTED, rejection_reason="not a fit"
    )

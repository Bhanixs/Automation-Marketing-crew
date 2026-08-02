"""
Communication API endpoints.

  POST /leads/{lead_id}/communication  — draft a client email (Communication Agent)
  GET  /leads/{lead_id}/communication  — fetch the latest email draft for a lead

Drafts are never sent automatically; they enter the CEO approval queue (STEP 10).
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query, status

from app.core.exceptions import NotFoundError
from app.schemas.common import ServiceVertical
from app.schemas.communication import EmailType
from app.services.communication_service import CommunicationService

router = APIRouter()


@router.post("/{lead_id}/communication", status_code=status.HTTP_201_CREATED,
             summary="Draft a client email for a lead")
async def generate_communication(
    lead_id: str,
    email_type: EmailType = Query(
        default=EmailType.LEAD_FOLLOW_UP, description="Type of email to draft."
    ),
    vertical: Optional[ServiceVertical] = Query(
        default=None, description="Override the vertical (defaults to the lead's)."
    ),
    proposal_id: Optional[str] = Query(
        default=None,
        description="Reference a specific proposal (defaults to the latest).",
    ),
) -> dict:
    service = CommunicationService()
    draft = await service.generate_for_lead(
        lead_id, email_type=email_type, vertical=vertical, proposal_id=proposal_id
    )
    return draft.model_dump(mode="json")


@router.get("/{lead_id}/communication", summary="Get the latest email draft for a lead")
async def get_latest_communication(lead_id: str) -> dict:
    service = CommunicationService()
    draft = await service.get_latest(lead_id)
    if draft is None:
        raise NotFoundError(f"No communication draft found for lead '{lead_id}'.")
    return draft.model_dump(mode="json")


@router.post("/{lead_id}/communication/send",
             summary="Send the latest APPROVED email for a lead (manual/retry)")
async def send_communication(lead_id: str) -> dict:
    # Normally email auto-sends on CEO approval; this is a manual/retry trigger.
    service = CommunicationService()
    draft = await service.send_latest_for_lead(lead_id)
    return draft.model_dump(mode="json")

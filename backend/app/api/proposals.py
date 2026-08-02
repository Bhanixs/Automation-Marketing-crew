"""
Proposal API endpoints.

  POST /leads/{lead_id}/proposal   — generate a proposal draft (Proposal Agent +
                                     authoritative pricing/clauses injected)
  GET  /leads/{lead_id}/proposal   — fetch the latest proposal for a lead
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query, status

from app.core.exceptions import NotFoundError
from app.schemas.common import ServiceVertical
from app.services.proposal_service import ProposalService

router = APIRouter()


@router.post("/{lead_id}/proposal", status_code=status.HTTP_201_CREATED,
             summary="Generate a proposal draft for a lead")
async def generate_proposal(
    lead_id: str,
    vertical: Optional[ServiceVertical] = Query(
        default=None, description="Override the vertical (defaults to the lead's)."
    ),
    base_price_inr: Optional[float] = Query(
        default=None, ge=0,
        description="Override the quoted ex-GST price (must be within the "
                    "selected package's range).",
    ),
) -> dict:
    service = ProposalService()
    proposal = await service.generate_for_lead(
        lead_id, vertical=vertical, base_price_inr=base_price_inr
    )
    return proposal.model_dump(mode="json")


@router.get("/{lead_id}/proposal", summary="Get the latest proposal for a lead")
async def get_latest_proposal(lead_id: str) -> dict:
    service = ProposalService()
    proposal = await service.get_latest(lead_id)
    if proposal is None:
        raise NotFoundError(f"No proposal found for lead '{lead_id}'.")
    return proposal.model_dump(mode="json")

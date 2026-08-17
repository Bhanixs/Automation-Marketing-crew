"""
Approval API endpoints (CEO approval queue).

  POST /approvals/proposals/{proposal_id}        — submit a proposal for approval
  POST /approvals/communications/{draft_id}      — submit an email draft for approval
  GET  /approvals                                — list pending approvals (by SLA)
  GET  /approvals/{approval_id}                  — fetch one approval request
  PUT  /approvals/{approval_id}/approve          — approve (optionally with edits)
  PUT  /approvals/{approval_id}/reject           — reject with a reason
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.core.auth import CurrentUser, get_current_user
from app.services.approval_service import ApprovalService

router = APIRouter()


class ApproveBody(BaseModel):
    notes: Optional[str] = None
    edited_content: Optional[dict] = Field(
        default=None,
        description="If the CEO edited before approving, the final content.",
    )


class RejectBody(BaseModel):
    reason: str = Field(description="Why the item was rejected (required).")


# --- submission ----------------------------------------------------------
@router.post("/proposals/{proposal_id}", status_code=status.HTTP_201_CREATED,
             summary="Submit a proposal for CEO approval")
async def submit_proposal(proposal_id: str) -> dict:
    request = await ApprovalService().submit_proposal(proposal_id)
    return request.model_dump(mode="json")


@router.post("/communications/{draft_id}", status_code=status.HTTP_201_CREATED,
             summary="Submit a communication draft for CEO approval")
async def submit_communication(draft_id: str) -> dict:
    request = await ApprovalService().submit_communication(draft_id)
    return request.model_dump(mode="json")


@router.post("/whatsapp/{draft_id}", status_code=status.HTTP_201_CREATED,
             summary="Submit a WhatsApp reply draft for CEO approval")
async def submit_whatsapp_message(draft_id: str) -> dict:
    request = await ApprovalService().submit_whatsapp_message(draft_id)
    return request.model_dump(mode="json")


# --- queue ---------------------------------------------------------------
@router.get("", summary="List pending approvals (most urgent SLA first)")
async def list_pending(limit: int = 100) -> dict:
    items = await ApprovalService().list_pending(limit=limit)
    return {"count": len(items), "items": [i.model_dump(mode="json") for i in items]}


@router.get("/{approval_id}", summary="Get one approval request")
async def get_approval(approval_id: str) -> dict:
    from app.core.exceptions import NotFoundError

    approval = await ApprovalService().get(approval_id)
    if approval is None:
        raise NotFoundError(f"Approval request '{approval_id}' not found.")
    return approval.model_dump(mode="json")


# --- decisions -----------------------------------------------------------
@router.put("/{approval_id}/approve", summary="Approve an item")
async def approve(
    approval_id: str,
    body: ApproveBody,
    user: CurrentUser = Depends(get_current_user),
) -> dict:
    request = await ApprovalService().approve(
        approval_id,
        actioned_by=user.display_name,
        notes=body.notes,
        edited_content=body.edited_content,
    )
    return request.model_dump(mode="json")


@router.put("/{approval_id}/reject", summary="Reject an item with a reason")
async def reject(
    approval_id: str,
    body: RejectBody,
    user: CurrentUser = Depends(get_current_user),
) -> dict:
    request = await ApprovalService().reject(
        approval_id,
        actioned_by=user.display_name,
        reason=body.reason,
    )
    return request.model_dump(mode="json")

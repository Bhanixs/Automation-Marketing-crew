"""
Marketing content API endpoints (Phase 7.1) + engagement capture (Phase 7.3).

  POST /marketing/content              — draft a piece of outbound content
  GET  /marketing/content               — list content drafts (optionally by status)
  GET  /marketing/content/{draft_id}    — fetch one draft
  POST /marketing/content/{draft_id}/approve  — approve a draft (CEO action;
                                                 publishes via Mixpost if configured)
  POST /marketing/content/{draft_id}/reject   — reject a draft (CEO action)
  POST /marketing/touches               — record an engagement touch, optionally
                                           matched to a known lead (feeds the scorer)
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.core.auth import CurrentUser, get_current_user
from app.schemas.common import ServiceVertical
from app.schemas.marketing_content import (
    ContentPlatform,
    ContentPurpose,
    EngagementEventType,
    MarketingContentStatus,
)
from app.services.marketing_content_service import MarketingContentService
from app.services.marketing_touch_service import MarketingTouchService

router = APIRouter()


class RejectBody(BaseModel):
    reason: str


@router.post("/content", status_code=status.HTTP_201_CREATED,
             summary="Draft a piece of outbound marketing content")
async def generate_content(
    platform: ContentPlatform = Query(...),
    purpose: ContentPurpose = Query(...),
    vertical: ServiceVertical = Query(...),
    topic_hint: Optional[str] = Query(default=None),
) -> dict:
    service = MarketingContentService()
    draft = await service.generate(
        platform=platform, purpose=purpose, vertical=vertical, topic_hint=topic_hint
    )
    return draft.model_dump(mode="json")


@router.get("/content", summary="List content drafts")
async def list_content(
    content_status: Optional[MarketingContentStatus] = Query(default=None, alias="status"),
) -> list[dict]:
    service = MarketingContentService()
    drafts = await service.list_drafts(status=content_status)
    return [d.model_dump(mode="json") for d in drafts]


@router.get("/content/{draft_id}", summary="Get one content draft")
async def get_content(draft_id: str) -> dict:
    service = MarketingContentService()
    draft = await service.get(draft_id)
    return draft.model_dump(mode="json")


@router.post("/content/{draft_id}/approve", summary="Approve a content draft")
async def approve_content(
    draft_id: str, user: CurrentUser = Depends(get_current_user)
) -> dict:
    service = MarketingContentService()
    draft = await service.approve(draft_id, actioned_by=user.display_name)
    return draft.model_dump(mode="json")


@router.post("/content/{draft_id}/reject", summary="Reject a content draft")
async def reject_content(
    draft_id: str, body: RejectBody, user: CurrentUser = Depends(get_current_user)
) -> dict:
    service = MarketingContentService()
    draft = await service.reject(draft_id, actioned_by=user.display_name, reason=body.reason)
    return draft.model_dump(mode="json")


class TouchBody(BaseModel):
    content_id: str
    prospect_identifier: str
    event_type: EngagementEventType
    lead_id: Optional[str] = None
    notes: Optional[str] = None


@router.post("/touches", status_code=status.HTTP_201_CREATED,
             summary="Record an engagement touch (Phase 7.3)")
async def record_touch(body: TouchBody) -> dict:
    service = MarketingTouchService()
    touch = await service.record_touch(
        content_id=body.content_id,
        prospect_identifier=body.prospect_identifier,
        event_type=body.event_type,
        lead_id=body.lead_id,
        notes=body.notes,
    )
    return touch.model_dump(mode="json")

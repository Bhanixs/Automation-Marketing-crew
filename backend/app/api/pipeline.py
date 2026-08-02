"""
Pipeline API endpoint — the full end-to-end workflow in one call.

  POST /pipeline/website-form  — capture a website lead and run the entire
                                 pipeline: qualify -> research -> proposal ->
                                 communication -> submit both for CEO approval.

NOTE: this runs up to four LLM stages with deliberate delays between them
(PIPELINE_STAGE_DELAY_SECONDS) to respect free-tier per-minute token budgets, so
the request can take a couple of minutes on the free tier.
"""

from __future__ import annotations

from fastapi import APIRouter, status

from app.schemas.lead import WebsiteLeadForm
from app.services.pipeline_service import PipelineService

router = APIRouter()


@router.post("/website-form", status_code=status.HTTP_201_CREATED,
             summary="Run the full AI pipeline for a new website lead")
async def run_pipeline_from_website_form(form: WebsiteLeadForm) -> dict:
    service = PipelineService()
    return await service.run_from_form(form)

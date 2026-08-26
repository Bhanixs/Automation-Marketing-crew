"""
Central registry of MongoDB collection names.

Using constants instead of raw strings everywhere prevents typos and gives a
single place to see every collection the system uses.
"""

from __future__ import annotations

LEAD_SUBMISSIONS = "lead_submissions"  # raw website form records (documentation)
LEADS = "leads"
RESEARCH_REPORTS = "research_reports"
PROPOSALS = "proposals"
COMMUNICATION_DRAFTS = "communication_drafts"
WHATSAPP_DRAFTS = "whatsapp_drafts"
APPROVAL_REQUESTS = "approval_requests"
ACTIVITY_LOGS = "activity_logs"
CONFIG_OVERRIDES = "config_overrides"  # admin-editable pricing/clauses/prompt content
MARKETING_CONTENT_DRAFTS = "marketing_content_drafts"  # Phase 7.1
MARKETING_TOUCHES = "marketing_touches"  # Phase 7.3 engagement capture

# All collections, handy for iteration (e.g. index creation, diagnostics).
ALL_COLLECTIONS: tuple[str, ...] = (
    LEAD_SUBMISSIONS,
    LEADS,
    RESEARCH_REPORTS,
    PROPOSALS,
    COMMUNICATION_DRAFTS,
    WHATSAPP_DRAFTS,
    APPROVAL_REQUESTS,
    ACTIVITY_LOGS,
    CONFIG_OVERRIDES,
    MARKETING_CONTENT_DRAFTS,
    MARKETING_TOUCHES,
)

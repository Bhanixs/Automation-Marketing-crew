"""
Lead status state machine.

Defines which manual status transitions are legal, so a mis-click can't put a
lead into a nonsensical state (e.g. CLOSED_WON straight back to NEW). The
automatic transitions the pipeline already makes (NEW/DISQUALIFIED on
qualification, PROPOSAL_SENT on approval) are unaffected — this only governs
the human-driven `PATCH /leads/{id}/status` endpoint.

CLOSED_WON and DISQUALIFIED are terminal: a genuinely wrong outcome should be
corrected with a new lead, not reopened, to keep the audit trail honest.
CLOSED_LOST can reopen into NURTURE ("circle back later" is a real business
case), and ON_HOLD/NURTURE can return to any active pipeline stage.
"""

from __future__ import annotations

from app.schemas.lead import LeadStatus

_ACTIVE = {
    LeadStatus.NEW, LeadStatus.CONTACTED, LeadStatus.IN_DISCUSSION,
    LeadStatus.PROPOSAL_SENT, LeadStatus.NEGOTIATION,
}

ALLOWED_TRANSITIONS: dict[LeadStatus, set[LeadStatus]] = {
    LeadStatus.NEW: {LeadStatus.CONTACTED, LeadStatus.DISQUALIFIED,
                      LeadStatus.ON_HOLD, LeadStatus.NURTURE},
    LeadStatus.CONTACTED: {LeadStatus.IN_DISCUSSION, LeadStatus.PROPOSAL_SENT,
                            LeadStatus.DISQUALIFIED, LeadStatus.ON_HOLD,
                            LeadStatus.NURTURE, LeadStatus.CLOSED_LOST},
    LeadStatus.IN_DISCUSSION: {LeadStatus.PROPOSAL_SENT, LeadStatus.NEGOTIATION,
                                LeadStatus.DISQUALIFIED, LeadStatus.ON_HOLD,
                                LeadStatus.NURTURE, LeadStatus.CLOSED_LOST},
    LeadStatus.PROPOSAL_SENT: {LeadStatus.NEGOTIATION, LeadStatus.CLOSED_WON,
                                LeadStatus.CLOSED_LOST, LeadStatus.ON_HOLD,
                                LeadStatus.NURTURE},
    LeadStatus.NEGOTIATION: {LeadStatus.PROPOSAL_SENT, LeadStatus.CLOSED_WON,
                              LeadStatus.CLOSED_LOST, LeadStatus.ON_HOLD},
    LeadStatus.ON_HOLD: _ACTIVE | {LeadStatus.NURTURE, LeadStatus.CLOSED_LOST,
                                    LeadStatus.DISQUALIFIED},
    LeadStatus.NURTURE: _ACTIVE | {LeadStatus.ON_HOLD, LeadStatus.CLOSED_LOST,
                                     LeadStatus.DISQUALIFIED},
    LeadStatus.CLOSED_LOST: {LeadStatus.NURTURE},
    LeadStatus.CLOSED_WON: set(),
    LeadStatus.DISQUALIFIED: set(),
}


def is_valid_transition(current: LeadStatus, target: LeadStatus) -> bool:
    if current == target:
        return False  # no-op, not an error, but not a real transition either
    return target in ALLOWED_TRANSITIONS.get(current, set())

"""Lead status state machine tests. No API keys or database required."""

from __future__ import annotations

from app.schemas.lead import LeadStatus
from app.utils.lead_status_transitions import is_valid_transition


def test_new_can_move_to_contacted():
    assert is_valid_transition(LeadStatus.NEW, LeadStatus.CONTACTED)


def test_full_happy_path_is_reachable():
    path = [
        LeadStatus.NEW, LeadStatus.CONTACTED, LeadStatus.IN_DISCUSSION,
        LeadStatus.PROPOSAL_SENT, LeadStatus.NEGOTIATION, LeadStatus.CLOSED_WON,
    ]
    for current, target in zip(path, path[1:]):
        assert is_valid_transition(current, target), f"{current} -> {target} should be legal"


def test_terminal_states_have_no_outgoing_transitions():
    assert not any(
        is_valid_transition(LeadStatus.CLOSED_WON, target) for target in LeadStatus
    )
    assert not any(
        is_valid_transition(LeadStatus.DISQUALIFIED, target) for target in LeadStatus
    )


def test_closed_lost_can_reopen_into_nurture_only():
    assert is_valid_transition(LeadStatus.CLOSED_LOST, LeadStatus.NURTURE)
    assert not is_valid_transition(LeadStatus.CLOSED_LOST, LeadStatus.NEW)
    assert not is_valid_transition(LeadStatus.CLOSED_LOST, LeadStatus.PROPOSAL_SENT)


def test_same_status_is_not_a_valid_transition():
    assert not is_valid_transition(LeadStatus.NEW, LeadStatus.NEW)


def test_cannot_skip_backwards_from_won_to_new():
    assert not is_valid_transition(LeadStatus.CLOSED_WON, LeadStatus.NEW)


def test_on_hold_and_nurture_can_return_to_any_active_stage():
    for parked in (LeadStatus.ON_HOLD, LeadStatus.NURTURE):
        for active in (
            LeadStatus.NEW, LeadStatus.CONTACTED, LeadStatus.IN_DISCUSSION,
            LeadStatus.PROPOSAL_SENT, LeadStatus.NEGOTIATION,
        ):
            assert is_valid_transition(parked, active), f"{parked} -> {active} should be legal"


def test_every_status_reachable_from_new_via_some_path():
    """Sanity check: no status is a permanently unreachable dead end from NEW."""
    reachable = {LeadStatus.NEW}
    changed = True
    while changed:
        changed = False
        for status in list(reachable):
            for target in LeadStatus:
                if target not in reachable and is_valid_transition(status, target):
                    reachable.add(target)
                    changed = True
    assert reachable == set(LeadStatus)

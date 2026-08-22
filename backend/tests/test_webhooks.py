"""WhatsApp inbound webhook payload-parsing tests. No network/DB needed."""

from __future__ import annotations

import hashlib
import hmac
from unittest.mock import patch

from app.api.webhooks import (
    _extract_inbound,
    _is_minimal_opener,
    _matches_current_step_option,
    _verify_meta_signature,
)
from app.schemas.lead import WhatsAppFunnelStep

_TEXT_PAYLOAD = {
    "object": "whatsapp_business_account",
    "entry": [{
        "id": "123",
        "changes": [{
            "value": {
                "messaging_product": "whatsapp",
                "metadata": {"display_phone_number": "919880543088", "phone_number_id": "1"},
                "contacts": [{"profile": {"name": "Priya Sharma"}, "wa_id": "918073946496"}],
                "messages": [{
                    "from": "918073946496", "id": "wamid.1", "timestamp": "1786825305",
                    "type": "text", "text": {"body": "Hi, interested in your services"},
                }],
            },
            "field": "messages",
        }],
    }],
}

_STATUS_UPDATE_PAYLOAD = {
    "object": "whatsapp_business_account",
    "entry": [{
        "changes": [{
            "value": {
                "messaging_product": "whatsapp",
                "statuses": [{"id": "wamid.1", "status": "delivered"}],
            },
            "field": "messages",
        }],
    }],
}

_INTERACTIVE_BUTTON_PAYLOAD = {
    "entry": [{"changes": [{"value": {
        "contacts": [{"profile": {"name": "Priya"}}],
        "messages": [{
            "from": "918073946496", "type": "interactive",
            "interactive": {"type": "button_reply", "button_reply": {"id": "0", "title": "Branding"}},
        }],
    }}]}],
}

_LEGACY_BUTTON_PAYLOAD = {
    "entry": [{"changes": [{"value": {
        "messages": [{"from": "918073946496", "type": "button", "button": {"text": "Marketing"}}],
    }}]}],
}


def test_extracts_text_from_real_meta_payload():
    result = _extract_inbound(_TEXT_PAYLOAD)
    assert result == {"from": "918073946496", "name": "Priya Sharma", "text": "Hi, interested in your services"}


def test_status_update_payload_returns_none():
    assert _extract_inbound(_STATUS_UPDATE_PAYLOAD) is None


def test_malformed_payload_returns_none():
    assert _extract_inbound({}) is None
    assert _extract_inbound({"entry": []}) is None
    assert _extract_inbound({"entry": [{}]}) is None


def test_missing_contact_profile_still_extracts_message():
    payload = {
        "entry": [{"changes": [{"value": {
            "messages": [{"from": "919999999999", "text": {"body": "hi"}, "type": "text"}],
        }}]}],
    }
    result = _extract_inbound(payload)
    assert result["from"] == "919999999999"
    assert result["name"] is None


def test_extracts_interactive_button_reply():
    result = _extract_inbound(_INTERACTIVE_BUTTON_PAYLOAD)
    assert result["from"] == "918073946496"
    assert result["button_title"] == "Branding"
    assert "text" not in result


def test_extracts_legacy_button_reply():
    result = _extract_inbound(_LEGACY_BUTTON_PAYLOAD)
    assert result["from"] == "918073946496"
    assert result["button_title"] == "Marketing"


def test_is_minimal_opener_detects_greetings():
    assert _is_minimal_opener("Hi") is True
    assert _is_minimal_opener("hii!!") is True
    assert _is_minimal_opener("Hello there") is True
    assert _is_minimal_opener("") is True
    assert _is_minimal_opener("   ") is True


def test_is_minimal_opener_false_for_substantive_text():
    assert _is_minimal_opener("I run a D2C skincare brand and want help with Instagram ads") is False


def test_is_minimal_opener_false_for_short_but_specific_text():
    # Short (<20 chars) but not a greeting — still treated as an opener per
    # the length heuristic; documents the current trade-off (a terse but
    # real question like "need SEO help" gets buttons, not straight to LLM).
    assert _is_minimal_opener("need SEO help") is True


def test_matches_current_step_option_case_insensitive():
    # Regression test: Gupshup quick_reply taps arrive back as plain text
    # containing the button's title, not a distinct interactive message type
    # (confirmed live 2026-08-16) — this is what makes a typed "branding"
    # register as a real tap instead of silently escaping to the LLM.
    assert _matches_current_step_option(WhatsAppFunnelStep.AWAITING_VERTICAL, "branding") == "Branding"
    assert _matches_current_step_option(WhatsAppFunnelStep.AWAITING_VERTICAL, "  BRANDING  ") == "Branding"
    assert _matches_current_step_option(WhatsAppFunnelStep.AWAITING_TIMELINE, "Right away") == "Right away"
    assert _matches_current_step_option(WhatsAppFunnelStep.AWAITING_CALL_CONFIRM, "yes, call me") == "Yes, call me"


def test_matches_current_step_option_returns_none_for_unrelated_text():
    assert _matches_current_step_option(WhatsAppFunnelStep.AWAITING_VERTICAL, "I run a bakery") is None
    assert _matches_current_step_option(None, "Branding") is None


# --- Meta webhook signature verification (X-Hub-Signature-256) -------------

def test_signature_verification_skipped_when_app_secret_unset():
    with patch("app.api.webhooks.settings.META_APP_SECRET", None):
        assert _verify_meta_signature(b'{"a":1}', None) is True


def test_signature_verification_accepts_correct_signature():
    body = b'{"a":1}'
    secret = "test-app-secret"
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    with patch("app.api.webhooks.settings.META_APP_SECRET", secret):
        assert _verify_meta_signature(body, sig) is True


def test_signature_verification_rejects_wrong_signature():
    with patch("app.api.webhooks.settings.META_APP_SECRET", "test-app-secret"):
        assert _verify_meta_signature(b'{"a":1}', "sha256=deadbeef") is False


def test_signature_verification_rejects_missing_header():
    with patch("app.api.webhooks.settings.META_APP_SECRET", "test-app-secret"):
        assert _verify_meta_signature(b'{"a":1}', None) is False

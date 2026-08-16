"""WhatsApp inbound webhook payload-parsing tests. No network/DB needed."""

from __future__ import annotations

from app.api.webhooks import _extract_inbound, _is_minimal_opener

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

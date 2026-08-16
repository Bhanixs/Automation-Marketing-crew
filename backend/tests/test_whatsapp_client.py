"""
WhatsApp client tests. Mocks httpx entirely — no real network calls, no API
keys needed. Verifies config-gating and error handling; the real endpoint/
auth/schema were confirmed live against Gupshup on 2026-08-16 (a real message
was submitted and delivered) — see utils/whatsapp_client.py docstring.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.core.exceptions import ConfigurationError
from app.utils.whatsapp_client import send_whatsapp_buttons, send_whatsapp_text


def _configured():
    return patch.multiple(
        "app.utils.whatsapp_client.settings",
        GUPSHUP_API_KEY="sk_test", GUPSHUP_APP_ID="app123", GUPSHUP_SOURCE_NUMBER="919880543088",
    )


def test_raises_configuration_error_when_unset():
    with patch.multiple(
        "app.utils.whatsapp_client.settings",
        GUPSHUP_API_KEY=None, GUPSHUP_APP_ID=None, GUPSHUP_SOURCE_NUMBER=None,
    ):
        with pytest.raises(ConfigurationError):
            send_whatsapp_text(to_number="919999999999", body="hi")


def test_sends_with_correct_endpoint_and_payload():
    mock_response = MagicMock(status_code=202, content=b'{"status":"submitted","messageId":"m1"}')
    mock_response.json.return_value = {"status": "submitted", "messageId": "m1"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_response

    with _configured(), patch("app.utils.whatsapp_client.httpx.Client", return_value=mock_client):
        result = send_whatsapp_text(to_number="919999999999", body="hello")

    assert result == {"status": "submitted", "messageId": "m1"}
    call = mock_client.__enter__.return_value.post.call_args
    assert call.args[0] == "https://api.gupshup.io/wa/api/v1/msg"
    assert call.kwargs["data"]["channel"] == "whatsapp"
    assert call.kwargs["data"]["source"] == "919880543088"
    assert call.kwargs["data"]["destination"] == "919999999999"
    assert call.kwargs["data"]["message"] == '{"type": "text", "text": "hello"}'
    assert call.kwargs["headers"]["apikey"] == "sk_test"
    assert call.kwargs["headers"]["Content-Type"] == "application/x-www-form-urlencoded"


def test_raises_runtime_error_on_http_failure():
    mock_response = MagicMock(status_code=400, content=b'{"message":"bad"}', text='{"message":"bad"}')
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_response

    with _configured(), patch("app.utils.whatsapp_client.httpx.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="WhatsApp send failed"):
            send_whatsapp_text(to_number="919999999999", body="hello")


def test_raises_runtime_error_when_status_not_submitted():
    mock_response = MagicMock(status_code=200, content=b'{"status":"error"}')
    mock_response.json.return_value = {"status": "error"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_response

    with _configured(), patch("app.utils.whatsapp_client.httpx.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="not submitted"):
            send_whatsapp_text(to_number="919999999999", body="hello")


def test_buttons_rejects_more_than_three_options():
    with _configured():
        with pytest.raises(ValueError, match="at most 3"):
            send_whatsapp_buttons(to_number="919999999999", body="q", options=["a", "b", "c", "d"])


def test_buttons_sends_quick_reply_schema():
    mock_response = MagicMock(status_code=202, content=b'{"status":"submitted","messageId":"m1"}')
    mock_response.json.return_value = {"status": "submitted", "messageId": "m1"}
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_response

    with _configured(), patch("app.utils.whatsapp_client.httpx.Client", return_value=mock_client):
        result = send_whatsapp_buttons(
            to_number="919999999999", body="What are you looking to grow?",
            options=["Branding", "Marketing", "Strategy/Tech"],
        )

    assert result == {"status": "submitted", "messageId": "m1"}
    call = mock_client.__enter__.return_value.post.call_args
    import json as _json
    message = _json.loads(call.kwargs["data"]["message"])
    assert message["type"] == "quick_reply"
    assert message["content"]["text"] == "What are you looking to grow?"
    assert [o["title"] for o in message["options"]] == ["Branding", "Marketing", "Strategy/Tech"]

"""
WhatsApp client tests. Mocks httpx entirely — no real network calls, no API
keys needed. Verifies config-gating, endpoint/payload shape, and error
handling for Meta's WhatsApp Cloud API (switched from Gupshup 2026-08-19 —
see utils/whatsapp_client.py docstring). Live send confirmation is a separate,
manual QA step (needs a real Meta App + verified number).
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.core.exceptions import ConfigurationError
from app.utils.whatsapp_client import send_whatsapp_buttons, send_whatsapp_text


def _configured():
    return patch.multiple(
        "app.utils.whatsapp_client.settings",
        META_WHATSAPP_ACCESS_TOKEN="EAAtest", META_WHATSAPP_PHONE_NUMBER_ID="1234567890",
        META_GRAPH_API_VERSION="v21.0",
    )


def test_raises_configuration_error_when_unset():
    with patch.multiple(
        "app.utils.whatsapp_client.settings",
        META_WHATSAPP_ACCESS_TOKEN=None, META_WHATSAPP_PHONE_NUMBER_ID=None,
    ):
        with pytest.raises(ConfigurationError):
            send_whatsapp_text(to_number="919999999999", body="hi")


def test_sends_with_correct_endpoint_and_payload():
    mock_response = MagicMock(status_code=200, content=b'{"messages":[{"id":"wamid.m1"}]}')
    mock_response.json.return_value = {"messages": [{"id": "wamid.m1"}]}
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_response

    with _configured(), patch("app.utils.whatsapp_client.httpx.Client", return_value=mock_client):
        result = send_whatsapp_text(to_number="919999999999", body="hello")

    assert result == {"messages": [{"id": "wamid.m1"}]}
    call = mock_client.__enter__.return_value.post.call_args
    assert call.args[0] == "https://graph.facebook.com/v21.0/1234567890/messages"
    assert call.kwargs["json"] == {
        "messaging_product": "whatsapp", "to": "919999999999",
        "type": "text", "text": {"body": "hello"},
    }
    assert call.kwargs["headers"]["Authorization"] == "Bearer EAAtest"
    assert call.kwargs["headers"]["Content-Type"] == "application/json"


def test_raises_runtime_error_on_http_failure():
    mock_response = MagicMock(status_code=400, content=b'{"error":"bad"}', text='{"error":"bad"}')
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_response

    with _configured(), patch("app.utils.whatsapp_client.httpx.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="WhatsApp send failed"):
            send_whatsapp_text(to_number="919999999999", body="hello")


def test_raises_runtime_error_when_no_message_id_returned():
    mock_response = MagicMock(status_code=200, content=b'{"messages":[]}')
    mock_response.json.return_value = {"messages": []}
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_response

    with _configured(), patch("app.utils.whatsapp_client.httpx.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="did not return a message id"):
            send_whatsapp_text(to_number="919999999999", body="hello")


def test_buttons_rejects_more_than_three_options():
    with _configured():
        with pytest.raises(ValueError, match="at most 3"):
            send_whatsapp_buttons(to_number="919999999999", body="q", options=["a", "b", "c", "d"])


def test_buttons_sends_interactive_reply_schema():
    mock_response = MagicMock(status_code=200, content=b'{"messages":[{"id":"wamid.m1"}]}')
    mock_response.json.return_value = {"messages": [{"id": "wamid.m1"}]}
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_response

    with _configured(), patch("app.utils.whatsapp_client.httpx.Client", return_value=mock_client):
        result = send_whatsapp_buttons(
            to_number="919999999999", body="What are you looking to grow?",
            options=["Branding", "Marketing", "Strategy/Tech"],
        )

    assert result == {"messages": [{"id": "wamid.m1"}]}
    call = mock_client.__enter__.return_value.post.call_args
    payload = call.kwargs["json"]
    assert payload["type"] == "interactive"
    assert payload["interactive"]["type"] == "button"
    assert payload["interactive"]["body"]["text"] == "What are you looking to grow?"
    titles = [b["reply"]["title"] for b in payload["interactive"]["action"]["buttons"]]
    assert titles == ["Branding", "Marketing", "Strategy/Tech"]

"""
STEP 1 verification tests — foundation & agent architecture.

These tests require no API keys and no database. They confirm the core
infrastructure imports cleanly, configuration loads, and the /health endpoint
responds. Run with:  pytest -q
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_settings_load_with_defaults():
    assert settings.APP_NAME
    assert settings.LLM_PROVIDER in ("gemini", "openai", "anthropic", "groq", "grok")
    assert 0.0 <= settings.LLM_TEMPERATURE <= 2.0


def test_health_endpoint_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "config" in body
    assert body["config"]["llm_provider"] == settings.LLM_PROVIDER


def test_versioned_health_endpoint_not_mounted():
    # Health is intentionally only at the root, not under the version prefix.
    response = client.get(f"{settings.API_V1_PREFIX}/health")
    assert response.status_code == 404


def test_llm_factory_importable():
    # Importing the factory must not require an API key (keys checked at call).
    from app.core.llm import get_llm  # noqa: F401

    assert callable(get_llm)


def test_base_agent_importable():
    from app.agents.base_agent import BaseAgent

    # BaseAgent is abstract and cannot be instantiated directly.
    assert getattr(BaseAgent, "__abstractmethods__", None)

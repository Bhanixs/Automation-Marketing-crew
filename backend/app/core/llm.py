"""
LLM provider factory.

This is the single place where a concrete LLM is constructed. Agents never
hard-code a model or provider; they call ``get_llm()`` and receive a configured
CrewAI ``LLM`` instance based on ``settings``. Switching providers is therefore
a one-line change in .env (LLM_PROVIDER + LLM_MODEL), with no code edits.

CrewAI delegates to LiteLLM, which expects a provider-prefixed model id such as
``gemini/gemini-2.0-flash`` or ``anthropic/claude-sonnet-4-6``. The mapping
below converts our clean ``LLM_PROVIDER`` value into that prefix.
"""

from __future__ import annotations

from functools import lru_cache

from crewai import LLM

from app.core.config import LLMProvider, settings
from app.core.exceptions import ConfigurationError
from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Maps our provider name -> the LiteLLM prefix CrewAI expects.
_PROVIDER_PREFIX: dict[LLMProvider, str] = {
    "gemini": "gemini",
    "openai": "openai",
    "anthropic": "anthropic",
    "groq": "groq",
    "grok": "xai",
}


def _build_model_id(provider: LLMProvider, model: str) -> str:
    """Return a LiteLLM-compatible ``provider/model`` id.

    If the caller already supplied a prefixed id (contains '/'), it is used
    verbatim so power users can pass exact LiteLLM strings.
    """
    if "/" in model:
        return model
    prefix = _PROVIDER_PREFIX.get(provider)
    if prefix is None:
        raise ConfigurationError(f"Unsupported LLM provider: '{provider}'.")
    return f"{prefix}/{model}"


@lru_cache
def get_llm(
    *,
    temperature: float | None = None,
    model: str | None = None,
    max_tokens: int | None = None,
) -> LLM:
    """Build (and cache) a configured CrewAI LLM instance.

    Args:
        temperature: Override the default sampling temperature for this LLM.
            Useful when an agent needs more deterministic output (e.g. 0.0 for
            proposal pricing) than the global default.
        model: Override the configured model id for this LLM.
        max_tokens: Override the output-token cap for this LLM. Bounding output
            keeps each request under tight free-tier per-minute token budgets.

    Raises:
        ConfigurationError: if the active provider has no API key configured.
    """
    provider = settings.LLM_PROVIDER
    resolved_model = model or settings.LLM_MODEL
    resolved_temp = settings.LLM_TEMPERATURE if temperature is None else temperature
    resolved_max = settings.LLM_MAX_TOKENS if max_tokens is None else max_tokens

    try:
        api_key = settings.require_llm_api_key()
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc

    model_id = _build_model_id(provider, resolved_model)
    logger.info("Initializing LLM: provider=%s model=%s temp=%s max_tokens=%s",
                provider, model_id, resolved_temp, resolved_max)

    return LLM(
        model=model_id,
        api_key=api_key,
        temperature=resolved_temp,
        max_tokens=resolved_max,
    )

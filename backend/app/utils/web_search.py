"""
Tavily web-search helper.

Used by the Research Agent's service to gather source material before the agent
synthesizes a structured report. Returning typed ``SearchResult`` objects keeps
the rest of the code clean, and ``format_results_for_prompt`` renders them as
brace-free text so they can be embedded safely in a CrewAI task description
(curly braces would break CrewAI's input interpolation).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings
from app.core.exceptions import ConfigurationError
from app.core.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class SearchResult:
    title: str
    url: str
    content: str


def _sanitize(text: str) -> str:
    """Remove curly braces so text is safe inside a .format-style template."""
    if not text:
        return ""
    return text.replace("{", "(").replace("}", ")")


def tavily_search(query: str, *, max_results: int = 5) -> list[SearchResult]:
    """Run a single Tavily search and return cleaned results.

    Raises:
        ConfigurationError: if the Tavily API key is not configured.
    """
    try:
        api_key = settings.require_tavily_key()
    except RuntimeError as exc:
        raise ConfigurationError(str(exc)) from exc

    # Imported lazily so the app boots even before tavily is installed/used.
    from tavily import TavilyClient

    client = TavilyClient(api_key=api_key)
    try:
        response = client.search(
            query=query, max_results=max_results, search_depth="basic"
        )
    except Exception as exc:  # noqa: BLE001 - normalize SDK/network errors
        logger.warning("Tavily search failed for '%s': %s", query, exc)
        return []

    results: list[SearchResult] = []
    for item in response.get("results", []):
        results.append(
            SearchResult(
                title=_sanitize(item.get("title", "")),
                url=item.get("url", ""),
                content=_sanitize(item.get("content", "")),
            )
        )
    return results


def multi_search(queries: list[str], *, per_query: int = 4) -> list[SearchResult]:
    """Run several queries and return de-duplicated results (by URL)."""
    seen: set[str] = set()
    collected: list[SearchResult] = []
    for query in queries:
        for result in tavily_search(query, max_results=per_query):
            if result.url and result.url not in seen:
                seen.add(result.url)
                collected.append(result)
    return collected


def format_results_for_prompt(
    results: list[SearchResult], *, max_results: int = 6, excerpt_chars: int = 300
) -> str:
    """Render search results as brace-free, numbered text for a prompt.

    Bounded by ``max_results`` and ``excerpt_chars`` to keep the prompt small
    enough for tight free-tier per-minute token budgets.
    """
    if not results:
        return "No search results were found."
    blocks = []
    for i, r in enumerate(results[:max_results], start=1):
        blocks.append(
            f"[{i}] {r.title}\n"
            f"    URL: {r.url}\n"
            f"    Excerpt: {r.content[:excerpt_chars]}"
        )
    return "\n\n".join(blocks)

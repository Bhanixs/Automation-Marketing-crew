"""
Admin-editable prompt content.

Only the agent's ``backstory`` (persona, tone, domain knowledge — the parts a
non-engineer would reasonably want to tune) is admin-editable. The
``role``/``goal`` and every task-description/expected-output string that
CrewAI needs to parse into a Pydantic schema stay in code — editing those
through an admin panel risks silently breaking output parsing, which is not
a trade a text-box UI should be able to make.

Keyed by each agent's ``BaseAgent.name`` (e.g. "lead_intelligence_agent").
"""

from __future__ import annotations

from app.core.config_cache import get_config_cache
from app.schemas.config_override import ConfigOverrideType


def get_backstory(agent_name: str, default: str) -> str:
    """Return the admin-edited backstory for an agent, or its hardcoded default."""
    patch = get_config_cache().get(ConfigOverrideType.PROMPT_BLOCK, agent_name)
    override = patch.get("backstory")
    return override if isinstance(override, str) and override.strip() else default

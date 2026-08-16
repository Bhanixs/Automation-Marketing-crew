"""
In-memory cache of published config overrides.

Pricing/legal-clause/prompt lookups happen on synchronous, hot code paths
(building an LLM prompt, computing a proposal price) that shouldn't have to
become async just to check for an admin override. Instead, all overrides are
loaded into this process-local cache once at startup and refreshed whenever
an admin saves a change — reads are then a plain dict lookup.

If MongoDB is unavailable at startup, the cache just stays empty and every
lookup falls back to the hardcoded defaults — same behavior as before this
existed. An admin's edit not taking effect because Mongo hiccuped is a much
smaller problem than the whole app refusing to boot.
"""

from __future__ import annotations

from typing import Any

from app.core.logging_config import get_logger
from app.schemas.config_override import ConfigOverrideType

logger = get_logger(__name__)


class ConfigCache:
    """Process-local cache of {type: {key: value}} overrides."""

    def __init__(self) -> None:
        self._data: dict[str, dict[str, dict[str, Any]]] = {
            t.value: {} for t in ConfigOverrideType
        }

    def get(self, type_: ConfigOverrideType, key: str) -> dict[str, Any]:
        """Return the override patch for (type, key), or {} if none exists."""
        return self._data.get(type_.value, {}).get(key, {})

    def get_all(self, type_: ConfigOverrideType) -> dict[str, dict[str, Any]]:
        return dict(self._data.get(type_.value, {}))

    def _set(self, type_: str, key: str, value: dict[str, Any]) -> None:
        self._data.setdefault(type_, {})[key] = value

    async def reload(self) -> None:
        """Reload every override from the database into memory."""
        # Local import avoids a circular import at module load time
        # (repository -> database.connection -> ... -> core.config_cache).
        from app.database.repositories import ConfigOverrideRepository

        try:
            overrides = await ConfigOverrideRepository().list_all()
        except Exception as exc:  # noqa: BLE001 - cache reload must never crash the app
            logger.warning("Config cache reload failed (using existing/empty cache): %s", exc)
            return

        # NOTE: AppBaseModel uses use_enum_values=True, so override.type is
        # already a plain str here (not a ConfigOverrideType instance).
        fresh: dict[str, dict[str, dict[str, Any]]] = {t.value: {} for t in ConfigOverrideType}
        for override in overrides:
            fresh.setdefault(override.type, {})[override.key] = override.value
        self._data = fresh
        logger.info(
            "Config cache reloaded: %s",
            {t: len(v) for t, v in self._data.items()},
        )


# Process-wide singleton — imported by pricing_packages.py, legal_clauses.py,
# and the prompts modules.
_cache = ConfigCache()


def get_config_cache() -> ConfigCache:
    return _cache

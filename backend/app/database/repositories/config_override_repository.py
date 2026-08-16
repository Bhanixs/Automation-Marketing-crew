"""Repository for admin-editable config overrides (pricing/clauses/prompts)."""

from __future__ import annotations

from typing import Any, Optional

from app.database import collections as col
from app.database.repositories.base import BaseRepository
from app.schemas.common import utcnow
from app.schemas.config_override import (
    ConfigOverride,
    ConfigOverrideHistoryEntry,
    ConfigOverrideType,
)

_MAX_HISTORY = 10


class ConfigOverrideRepository(BaseRepository[ConfigOverride]):
    model = ConfigOverride
    collection_name = col.CONFIG_OVERRIDES

    async def get_by_key(
        self, type_: ConfigOverrideType, key: str
    ) -> Optional[ConfigOverride]:
        doc = await self.collection.find_one({"type": type_.value, "key": key})
        return self._to_model(doc) if doc else None

    async def list_all(self, type_: Optional[ConfigOverrideType] = None) -> list[ConfigOverride]:
        filter_ = {"type": type_.value} if type_ else None
        return await self.list(filter_, limit=500, sort_by="key", descending=False)

    async def set_override(
        self,
        type_: ConfigOverrideType,
        key: str,
        value: dict[str, Any],
        *,
        updated_by: str,
    ) -> ConfigOverride:
        """Create or update the override for (type, key), keeping edit history.

        The previous value (if any) is prepended to history, capped at the
        last 10 edits, so a bad edit is a one-click revert.
        """
        existing = await self.get_by_key(type_, key)
        if existing is None:
            created = await self.create(
                ConfigOverride(type=type_, key=key, value=value, updated_by=updated_by)
            )
            return created

        new_history = [
            ConfigOverrideHistoryEntry(value=existing.value, replaced_by=updated_by).model_dump()
        ] + [h.model_dump() if isinstance(h, ConfigOverrideHistoryEntry) else h for h in existing.history]
        new_history = new_history[:_MAX_HISTORY]

        updated = await self.update(
            existing.id,
            {"value": value, "updated_by": updated_by, "history": new_history},
        )
        return updated or existing

    async def revert_last(self, type_: ConfigOverrideType, key: str) -> Optional[ConfigOverride]:
        """Pop the most recent history entry back into the live value."""
        existing = await self.get_by_key(type_, key)
        if existing is None or not existing.history:
            return None
        previous, *rest = existing.history
        updated = await self.update(
            existing.id,
            {
                "value": previous.value if isinstance(previous, ConfigOverrideHistoryEntry) else previous["value"],
                "history": [h.model_dump() if isinstance(h, ConfigOverrideHistoryEntry) else h for h in rest],
                "updated_at": utcnow(),
            },
        )
        return updated

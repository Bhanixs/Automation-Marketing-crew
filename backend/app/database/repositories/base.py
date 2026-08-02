"""
Generic async repository.

``BaseRepository`` provides typed CRUD over a single MongoDB collection for a
given Pydantic model. It encapsulates the two things every repository needs to
get right:

  * **id mapping** — MongoDB uses an ObjectId ``_id``; our models expose a string
    ``id`` (aliased to ``_id``). Conversion happens in one place here.
  * **serialization** — models are dumped with enum values + aliases for storage,
    and ``updated_at`` is refreshed on every update.

Concrete repositories subclass this and add query methods specific to their
collection.
"""

from __future__ import annotations

from typing import Any, Generic, Optional, Sequence, TypeVar

from bson import ObjectId
from bson.errors import InvalidId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import ValidationError as PydanticValidationError
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import PyMongoError

from app.core.exceptions import DatabaseError
from app.core.logging_config import get_logger
from app.database.connection import get_database
from app.schemas.common import MongoBaseModel, utcnow

logger = get_logger(__name__)

T = TypeVar("T", bound=MongoBaseModel)


def to_object_id(value: str | ObjectId) -> Optional[ObjectId]:
    """Convert a string id to ObjectId, or None if it is not a valid id."""
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


class BaseRepository(Generic[T]):
    """Async CRUD repository for a Pydantic-modeled collection."""

    #: The Pydantic model this repository stores.
    model: type[T]
    #: The MongoDB collection name.
    collection_name: str

    def __init__(self, db: Optional[AsyncIOMotorDatabase] = None) -> None:
        self._db = db or get_database()
        self.collection = self._db[self.collection_name]

    # --- (de)serialization helpers ---------------------------------------
    def _to_model(self, doc: dict[str, Any]) -> T:
        doc = dict(doc)
        if isinstance(doc.get("_id"), ObjectId):
            doc["_id"] = str(doc["_id"])
        return self.model.model_validate(doc)

    def _safe_to_model(self, doc: dict[str, Any]) -> Optional[T]:
        """Parse a doc, returning None (and logging) if it fails validation.

        Keeps a single malformed/legacy document from breaking a whole list
        query (e.g. old leads written by another system in a different shape).
        """
        try:
            return self._to_model(doc)
        except PydanticValidationError as exc:
            logger.warning(
                "Skipping malformed '%s' document _id=%s: %s",
                self.collection_name, doc.get("_id"), exc.errors()[0].get("loc"),
            )
            return None

    def _to_doc(self, obj: T) -> dict[str, Any]:
        data = obj.model_dump(by_alias=True)
        # Let MongoDB generate the _id on insert.
        data.pop("_id", None)
        return data

    # --- CRUD ------------------------------------------------------------
    async def create(self, obj: T) -> T:
        """Insert a new document and return it with its generated id.

        Timestamps are stamped server-side here, overriding any values an LLM
        may have hallucinated into created_at/updated_at on AI-generated models.
        """
        doc = self._to_doc(obj)
        now = utcnow()
        doc["created_at"] = now
        doc["updated_at"] = now
        try:
            result = await self.collection.insert_one(doc)
        except PyMongoError as exc:
            raise DatabaseError(
                f"Failed to insert into '{self.collection_name}'.",
                details=str(exc),
            ) from exc
        obj.id = str(result.inserted_id)
        obj.created_at = now
        obj.updated_at = now
        return obj

    async def get(self, id_: str) -> Optional[T]:
        """Fetch a document by id, or None if not found / invalid id."""
        oid = to_object_id(id_)
        if oid is None:
            return None
        doc = await self.collection.find_one({"_id": oid})
        return self._to_model(doc) if doc else None

    async def update(self, id_: str, fields: dict[str, Any]) -> Optional[T]:
        """Apply a partial $set update and return the updated document."""
        oid = to_object_id(id_)
        if oid is None:
            return None
        fields = {**fields, "updated_at": utcnow()}
        try:
            doc = await self.collection.find_one_and_update(
                {"_id": oid},
                {"$set": fields},
                return_document=True,  # pymongo.ReturnDocument.AFTER
            )
        except PyMongoError as exc:
            raise DatabaseError(
                f"Failed to update '{self.collection_name}'.", details=str(exc)
            ) from exc
        return self._to_model(doc) if doc else None

    async def delete(self, id_: str) -> bool:
        """Delete a document by id. Returns True if one was removed."""
        oid = to_object_id(id_)
        if oid is None:
            return False
        result = await self.collection.delete_one({"_id": oid})
        return result.deleted_count == 1

    async def list(
        self,
        filter_: Optional[dict[str, Any]] = None,
        *,
        limit: int = 50,
        skip: int = 0,
        sort_by: str = "created_at",
        descending: bool = True,
    ) -> list[T]:
        """Return a filtered, paginated, sorted list of documents."""
        direction = DESCENDING if descending else ASCENDING
        cursor = (
            self.collection.find(filter_ or {})
            .sort(sort_by, direction)
            .skip(skip)
            .limit(limit)
        )
        results: list[T] = []
        async for doc in cursor:
            model = self._safe_to_model(doc)
            if model is not None:
                results.append(model)
        return results

    async def count(self, filter_: Optional[dict[str, Any]] = None) -> int:
        """Count documents matching a filter."""
        return await self.collection.count_documents(filter_ or {})

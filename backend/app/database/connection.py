"""
MongoDB connection management (async, via Motor).

A single ``AsyncIOMotorClient`` is created at application startup and shared
across the app (Motor manages its own connection pool internally). Use
``get_database()`` from repositories/services to obtain the active database
handle. The client is closed cleanly on shutdown.

Design notes:
  * Short server-selection timeout so a bad URI / network fails fast with a
    clear error instead of hanging the request.
  * If MONGODB_URI is not configured, startup logs a warning and skips the
    connection so the app still boots (useful before STEP 2 credentials exist).
    Any code that calls ``get_database()`` without a connection gets a clear
    DatabaseError.
"""

from __future__ import annotations

from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import PyMongoError

from app.core.config import settings
from app.core.exceptions import DatabaseError
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class _Mongo:
    """Holds the process-wide Motor client and database handle."""

    client: Optional[AsyncIOMotorClient] = None
    database: Optional[AsyncIOMotorDatabase] = None


_mongo = _Mongo()


async def connect_to_mongo() -> bool:
    """Create the Motor client and verify connectivity with a ping.

    Returns:
        True if connected, False if skipped because no URI is configured.

    Raises:
        DatabaseError: if a URI is set but the connection/ping fails.
    """
    if not settings.MONGODB_URI:
        logger.warning(
            "MONGODB_URI is not set - skipping database connection. "
            "Set it in .env to enable persistence."
        )
        return False

    logger.info("Connecting to MongoDB (db=%s)...", settings.MONGODB_DB_NAME)
    client: AsyncIOMotorClient = AsyncIOMotorClient(
        settings.MONGODB_URI,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        uuidRepresentation="standard",
    )

    try:
        # 'ping' forces actual server selection so misconfig fails immediately.
        await client.admin.command("ping")
    except PyMongoError as exc:
        client.close()
        logger.error("MongoDB connection failed: %s", exc)
        raise DatabaseError(
            "Could not connect to MongoDB. Check MONGODB_URI, network access "
            "(IP allowlist), and credentials.",
            details=str(exc),
        ) from exc

    _mongo.client = client
    _mongo.database = client[settings.MONGODB_DB_NAME]
    logger.info("MongoDB connected successfully.")
    return True


async def close_mongo_connection() -> None:
    """Close the Motor client on shutdown."""
    if _mongo.client is not None:
        _mongo.client.close()
        _mongo.client = None
        _mongo.database = None
        logger.info("MongoDB connection closed.")


def get_database() -> AsyncIOMotorDatabase:
    """Return the active database handle, or raise if not connected."""
    if _mongo.database is None:
        raise DatabaseError(
            "Database is not connected. Ensure MONGODB_URI is set and the "
            "application started successfully."
        )
    return _mongo.database


async def ping() -> bool:
    """Return True if the database responds to a ping, else False."""
    if _mongo.client is None:
        return False
    try:
        await _mongo.client.admin.command("ping")
        return True
    except PyMongoError:
        return False


def is_connected() -> bool:
    """Cheap, non-async check of whether a connection has been established."""
    return _mongo.database is not None

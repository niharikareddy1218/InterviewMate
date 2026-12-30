import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import certifi
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import PyMongoError

from app.core.config import settings

logger = logging.getLogger(__name__)

REQUIRED_COLLECTIONS = (
    "candidates",
    "resumes",
    "interviews",
    "turns",
    "evaluations",
    "reports",
)

_mongo_client: AsyncIOMotorClient | None = None
_database: AsyncIOMotorDatabase | None = None


async def connect_to_mongodb() -> None:
    """Connect to MongoDB, verify the connection, and initialize collections."""
    global _mongo_client, _database

    if _mongo_client is not None:
        return

    if not settings.mongo_uri or not settings.mongo_db_name:
        raise RuntimeError(
            "MONGO_URI and MONGO_DB_NAME must be configured in the environment"
        )

    try:
        _mongo_client = AsyncIOMotorClient(
            settings.mongo_uri,
            serverSelectionTimeoutMS=5000,
            tlsCAFile=certifi.where(),
        )
        _database = _mongo_client[settings.mongo_db_name]

        await _database.command("ping")

        existing_collections = set(await _database.list_collection_names())
        for collection_name in REQUIRED_COLLECTIONS:
            if collection_name not in existing_collections:
                await _database.create_collection(collection_name)

        await _database["evaluations"].create_index(
            "interview_id",
            unique=True,
        )
        await _database["reports"].create_index(
            "interview_id",
            unique=True,
        )

        logger.info(
            "Connected to MongoDB database %s",
            settings.mongo_db_name,
        )
    except PyMongoError as exc:
        await close_mongodb_connection()
        logger.exception("Could not connect to MongoDB")
        raise RuntimeError("MongoDB connection failed") from exc


async def close_mongodb_connection() -> None:
    """Close the MongoDB client and clear module-level references."""
    global _mongo_client, _database

    if _mongo_client is not None:
        _mongo_client.close()

    _mongo_client = None
    _database = None


def get_database() -> AsyncIOMotorDatabase:
    """Return the active MongoDB database."""
    if _database is None:
        raise RuntimeError("MongoDB is not initialized")
    return _database


@asynccontextmanager
async def mongodb_lifespan() -> AsyncIterator[None]:
    """Manage the MongoDB connection for the FastAPI application lifespan."""
    await connect_to_mongodb()
    try:
        yield
    finally:
        await close_mongodb_connection()

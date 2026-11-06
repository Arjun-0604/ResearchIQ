"""
DEPRECATED: ResearchIQ has migrated from MongoDB Atlas to local SQLite with SQLAlchemy async ORM (WAL mode).
See `app.database.sqlite` and `app.database.models` for the active database engine and models.
This file is preserved solely as a legacy fallback reference and is not used by the application runtime.
"""

import os
import logging
import warnings

warnings.warn(
    "app.database.mongodb is deprecated and replaced by app.database.sqlite.",
    DeprecationWarning,
    stacklevel=2
)
import certifi
from motor.motor_asyncio import AsyncIOMotorClient
from app.config.settings import settings

logger = logging.getLogger(__name__)

client = None
db = None
_db_connected = False

async def connect_db():
    global client, db, _db_connected
    try:
        client_kwargs = {
            "serverSelectionTimeoutMS": 5000,
            "connectTimeoutMS": 5000,
        }
        uri = settings.MONGO_URI.lower()
        if uri.startswith("mongodb+srv://") or "tls=true" in uri or "ssl=true" in uri:
            client_kwargs["tlsCAFile"] = certifi.where()

        client = AsyncIOMotorClient(
            settings.MONGO_URI,
            **client_kwargs,
        )
        db = client[settings.DATABASE_NAME]

        # Verify connection with a non-destructive ping
        await client.admin.command("ping")

        # Initialize collections & indexes
        await db.users.create_index("email", unique=True)
        await db.documents.create_index("user_id")
        await db.conversations.create_index("user_id")
        await db.messages.create_index("conversation_id")
        await db.research_tasks.create_index("user_id")

        _db_connected = True
        logger.info("Successfully connected to MongoDB.")
    except Exception as exc:
        _db_connected = False
        logger.error(
            f"Unable to connect to MongoDB ({exc.__class__.__name__}: {exc}). "
            "Server will continue to run, but database features will report degraded status."
        )

    os.makedirs(settings.UPLOAD_DIRECTORY, exist_ok=True)

async def close_db():
    global client, _db_connected
    if client is not None:
        client.close()
    _db_connected = False

def get_database():
    return db

def is_database_connected() -> bool:
    return _db_connected

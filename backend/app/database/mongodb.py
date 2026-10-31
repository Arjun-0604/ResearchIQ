import os
from motor.motor_asyncio import AsyncIOMotorClient
from app.config.settings import settings

client = None
db = None

async def connect_db():
    global client, db
    client = AsyncIOMotorClient(settings.MONGO_URI)
    db = client[settings.DATABASE_NAME]

    await db.users.create_index("email", unique=True)
    await db.documents.create_index("user_id")
    await db.conversations.create_index("user_id")
    await db.messages.create_index("conversation_id")
    await db.research_tasks.create_index("user_id")

    os.makedirs(settings.UPLOAD_DIRECTORY, exist_ok=True)

async def close_db():
    global client
    if client is not None:
        client.close()

def get_database():
    return db

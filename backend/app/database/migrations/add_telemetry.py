import logging
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

logger = logging.getLogger(__name__)


async def upgrade(conn: AsyncConnection):
    """
    Additive, non-destructive migration to add telemetry tracking:
    1. Adds nullable 'telemetry' JSON column to 'messages' table if not present.
    2. Adds nullable 'telemetry' JSON column to 'research_tasks' table if not present.
    3. Creates 'usage_telemetry' table for detailed audit trails if not present.
    4. Sets PRAGMA user_version to 2.
    """
    logger.info("Executing migration: upgrade -> telemetry schema")

    # 1. Check columns in messages table
    res = await conn.execute(text("PRAGMA table_info(messages)"))
    columns_messages = [row[1] for row in res.fetchall()]
    if "telemetry" not in columns_messages:
        await conn.execute(text("ALTER TABLE messages ADD COLUMN telemetry JSON DEFAULT '{}'"))
        logger.info("Added 'telemetry' column to 'messages' table.")

    # 2. Check columns in research_tasks table
    res = await conn.execute(text("PRAGMA table_info(research_tasks)"))
    columns_research = [row[1] for row in res.fetchall()]
    if "telemetry" not in columns_research:
        await conn.execute(text("ALTER TABLE research_tasks ADD COLUMN telemetry JSON DEFAULT '{}'"))
        logger.info("Added 'telemetry' column to 'research_tasks' table.")

    # 3. Create usage_telemetry table if not exists
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS usage_telemetry (
        id VARCHAR(64) PRIMARY KEY,
        user_id VARCHAR(64) NOT NULL,
        task_type VARCHAR(50) NOT NULL,
        reference_id VARCHAR(64),
        provider VARCHAR(100) NOT NULL,
        model VARCHAR(100) NOT NULL,
        prompt_tokens INTEGER NOT NULL DEFAULT 0,
        completion_tokens INTEGER NOT NULL DEFAULT 0,
        total_tokens INTEGER NOT NULL DEFAULT 0,
        estimated_cost_usd FLOAT NOT NULL DEFAULT 0.0,
        usage_source VARCHAR(50) NOT NULL DEFAULT 'provider_reported',
        created_at DATETIME NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """
    await conn.execute(text(create_table_sql))
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_usage_telemetry_user_id ON usage_telemetry (user_id)"))
    await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_usage_telemetry_reference_id ON usage_telemetry (reference_id)"))

    # 4. Update schema version
    await conn.execute(text("PRAGMA user_version = 2"))
    logger.info("Telemetry migration complete. Schema user_version set to 2.")


async def downgrade(conn: AsyncConnection):
    """
    Reversible migration step:
    1. Drops 'usage_telemetry' table.
    2. Drops 'telemetry' column from 'messages' and 'research_tasks' if supported.
    3. Resets PRAGMA user_version to 1.
    """
    logger.info("Executing migration: downgrade -> revert telemetry schema")
    await conn.execute(text("DROP TABLE IF EXISTS usage_telemetry"))

    # SQLite 3.35.0+ supports DROP COLUMN
    try:
        await conn.execute(text("ALTER TABLE messages DROP COLUMN telemetry"))
    except Exception as e:
        logger.warning(f"Could not drop 'telemetry' from messages: {e}")

    try:
        await conn.execute(text("ALTER TABLE research_tasks DROP COLUMN telemetry"))
    except Exception as e:
        logger.warning(f"Could not drop 'telemetry' from research_tasks: {e}")

    await conn.execute(text("PRAGMA user_version = 1"))
    logger.info("Downgrade complete. Schema user_version reset to 1.")

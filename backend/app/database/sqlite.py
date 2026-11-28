import os
import asyncio
import logging
from pathlib import Path
from typing import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import event, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
    AsyncEngine,
)
from sqlalchemy.pool import StaticPool

from app.config.settings import settings
from app.database.models import Base

logger = logging.getLogger(__name__)

engine: AsyncEngine | None = None
async_session_maker: async_sessionmaker[AsyncSession] | None = None
_is_connected: bool = False
_engine_loop: asyncio.AbstractEventLoop | None = None


def reset_engine_loop():
    global engine, async_session_maker, _is_connected, _engine_loop
    engine = None
    async_session_maker = None
    _is_connected = False
    _engine_loop = None


def _get_current_loop() -> asyncio.AbstractEventLoop | None:
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return None


def _resolve_db_url() -> tuple[str, bool]:
    """
    Resolves the database URL and determines if it is an in-memory SQLite database.
    Guarantees default and relative URLs are deterministically anchored to settings.BACKEND_DIR.
    """
    raw_url = getattr(settings, "DATABASE_URL", None)
    if not raw_url:
        data_dir = getattr(settings, "DATA_DIRECTORY", None)
        if data_dir:
            data_path = Path(data_dir).resolve()
        else:
            backend_dir = getattr(settings, "BACKEND_DIR", Path(__file__).resolve().parent.parent.parent)
            data_path = (backend_dir / "data").resolve()
        data_path.mkdir(parents=True, exist_ok=True)
        db_path = data_path / "researchiq.db"
        raw_url = f"sqlite+aiosqlite:///{db_path.as_posix()}"

    is_memory = ":memory:" in raw_url
    return raw_url, is_memory


def _extract_db_path(db_url: str) -> Path | None:
    """
    Safely extracts the filesystem path from a sqlite+aiosqlite:// URL
    using SQLAlchemy URL parsing. Correctly distinguishes and handles:
      - In-memory database: sqlite+aiosqlite:///:memory: -> None
      - Windows drive-letter: sqlite+aiosqlite:///C:/data/db -> Path('C:/data/db') (is_absolute() == True)
      - POSIX absolute:      sqlite+aiosqlite:////app/data/db -> Path('/app/data/db') (is_absolute() == True)
      - Relative URLs:       sqlite+aiosqlite:///./data/db -> Path(...) anchored to settings.BACKEND_DIR
    """
    if not db_url or ":memory:" in db_url:
        return None

    try:
        parsed = make_url(db_url)
        database = parsed.database
        if not database or database == ":memory:":
            return None
        p = Path(database)
        if not p.is_absolute():
            backend_dir = getattr(settings, "BACKEND_DIR", Path(__file__).resolve().parent.parent.parent)
            return (backend_dir / p).resolve()
        return p
    except Exception:
        # Fallback for bare path strings
        prefix = "sqlite+aiosqlite://"
        if db_url.startswith(prefix):
            db_url = db_url[len(prefix):]
        # Check Windows drive letter e.g. /C:/ or /C:\
        if len(db_url) >= 3 and db_url[0] == "/" and db_url[2] == ":":
            return Path(db_url[1:])
        return Path(db_url)


def get_engine() -> AsyncEngine:
    global engine
    if engine is None:
        raise RuntimeError("Database engine is not initialized. Call init_db() first.")
    return engine


async def _migrate_sqlite_schema(conn):
    """
    Safely and idempotently migrates the SQLite database schema without data loss.
    Adds missing columns to existing tables using native ALTER TABLE.
    """
    pragma_info = await conn.execute(text("PRAGMA table_info(research_tasks)"))
    rows = pragma_info.fetchall()
    if rows:
        existing_cols = {row[1] for row in rows}
        if "model" not in existing_cols:
            logger.info("Migrating SQLite schema: adding 'model' column to research_tasks")
            await conn.execute(text("ALTER TABLE research_tasks ADD COLUMN model VARCHAR(100)"))
        if "temperature" not in existing_cols:
            logger.info("Migrating SQLite schema: adding 'temperature' column to research_tasks")
            await conn.execute(text("ALTER TABLE research_tasks ADD COLUMN temperature FLOAT"))

    res = await conn.execute(text("PRAGMA user_version"))
    current_version = res.scalar() or 0
    if current_version < 2:
        await conn.execute(text("PRAGMA user_version = 2"))


async def init_db(custom_url: str | None = None, force_reconnect: bool = False):
    """
    Initializes the SQLite async engine, sets connection-level PRAGMAs,
    WAL mode, and creates tables idempotently.
    """
    global engine, async_session_maker, _is_connected, _engine_loop

    current_loop = _get_current_loop()

    if _is_connected and not force_reconnect and engine is not None and (_engine_loop is None or _engine_loop is current_loop):
        return

    _engine_loop = current_loop
    db_url, is_memory = (custom_url, ":memory:" in custom_url) if custom_url else _resolve_db_url()

    engine_kwargs: dict = {"echo": False}
    if is_memory:
        # In-memory SQLite: use StaticPool and disable same_thread check
        engine_kwargs["connect_args"] = {"check_same_thread": False}
        engine_kwargs["poolclass"] = StaticPool
    else:
        # Ensure parent directory exists for file-based database
        db_file = _extract_db_path(db_url)
        if db_file is not None:
            db_file.parent.mkdir(parents=True, exist_ok=True)
        engine_kwargs["connect_args"] = {"timeout": 30}

    engine = create_async_engine(db_url, **engine_kwargs)

    # Attach connection-level PRAGMAs hook
    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA busy_timeout = 5000")
        cursor.execute("PRAGMA synchronous = NORMAL")
        cursor.close()

    async_session_maker = async_sessionmaker(
        engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    # Database-level initialization
    async with engine.connect() as conn:
        if not is_memory:
            # WAL mode is a persistent database setting, set once
            await conn.execute(text("PRAGMA journal_mode = WAL"))

    # Create tables idempotently and record schema version
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _migrate_sqlite_schema(conn)

    _is_connected = True
    logger.info(f"SQLite database initialized successfully ({db_url})")


async def close_db():
    global engine, async_session_maker, _is_connected, _engine_loop
    if engine is not None:
        try:
            await engine.dispose()
        except Exception:
            pass
        engine = None
        async_session_maker = None
    _is_connected = False
    _engine_loop = None
    logger.info("SQLite database connection closed.")


def is_database_connected() -> bool:
    return _is_connected


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    global async_session_maker, _engine_loop
    current_loop = _get_current_loop()
    if async_session_maker is None or (_engine_loop is not None and _engine_loop is not current_loop):
        await init_db(force_reconnect=True)
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@asynccontextmanager
async def session_scope() -> AsyncGenerator[AsyncSession, None]:
    """Async context manager for background services / tasks."""
    global async_session_maker, _engine_loop
    current_loop = _get_current_loop()
    if async_session_maker is None or (_engine_loop is not None and _engine_loop is not current_loop):
        await init_db(force_reconnect=True)
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

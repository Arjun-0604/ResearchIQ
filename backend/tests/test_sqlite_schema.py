import pytest
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import text, select

from app.database.sqlite import init_db, close_db, session_scope, is_database_connected
from app.database.models import User, Document, Conversation, Message, ResearchTask


@pytest.fixture(autouse=True)
async def setup_test_db():
    await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)
    yield
    await close_db()


@pytest.mark.anyio
async def test_schema_tables_and_pragmas():
    assert is_database_connected() is True

    async with session_scope() as session:
        # Check foreign_keys pragma is enabled
        fk_res = await session.execute(text("PRAGMA foreign_keys"))
        assert fk_res.scalar() == 1, "PRAGMA foreign_keys must be ON"

        # Check busy_timeout
        bt_res = await session.execute(text("PRAGMA busy_timeout"))
        assert bt_res.scalar() == 5000, "PRAGMA busy_timeout must be 5000"

        # Check user_version
        uv_res = await session.execute(text("PRAGMA user_version"))
        assert uv_res.scalar() == 1, "PRAGMA user_version must be 1"

        # Check tables exist
        tables_res = await session.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        table_names = set(r[0] for r in tables_res.fetchall())
        expected_tables = {"users", "documents", "conversations", "messages", "research_tasks"}
        assert expected_tables.issubset(table_names), f"Missing tables: {expected_tables - table_names}"


@pytest.mark.anyio
async def test_utc_datetime_and_json_columns():
    now_utc = datetime.now(timezone.utc)
    user_id = uuid4().hex
    user = User(
        id=user_id,
        name="Test User",
        email=f"test_{uuid4().hex[:6]}@example.com",
        password_hash="fake_hash",
        created_at=now_utc,
    )

    async with session_scope() as session:
        session.add(user)

    async with session_scope() as session:
        fetched_user = await session.get(User, user_id)
        assert fetched_user is not None
        assert fetched_user.created_at.tzinfo is not None, "Timestamp must be timezone-aware"
        assert fetched_user.created_at.tzinfo == timezone.utc

        # Test Document with JSON summary
        doc = Document(
            id=uuid4().hex,
            user_id=user_id,
            filename="test.pdf",
            original_filename="original.pdf",
            file_size=1024,
            status="ready",
            summary={"key_points": ["point 1", "point 2"]},
        )
        session.add(doc)

        # Test Conversation & Message with JSON sources and verification
        conv = Conversation(
            id=uuid4().hex,
            user_id=user_id,
            title="Test Chat",
        )
        session.add(conv)
        await session.flush()

        msg = Message(
            id=uuid4().hex,
            conversation_id=conv.id,
            role="assistant",
            content="Hello answer",
            sources=[{"document_id": doc.id, "passage_text": "sample text", "page": 1}],
            verification={"status": "verified", "entailment_score": 0.95},
        )
        session.add(msg)

    async with session_scope() as session:
        fetched_msg = (await session.execute(select(Message).where(Message.conversation_id == conv.id))).scalar_one()
        assert fetched_msg.content == "Hello answer"
        assert isinstance(fetched_msg.sources, list)
        assert fetched_msg.sources[0]["document_id"] == doc.id
        assert fetched_msg.sources[0]["passage_text"] == "sample text"
        assert fetched_msg.verification["status"] == "verified"


@pytest.mark.anyio
async def test_foreign_key_cascading_deletion():
    user_id = uuid4().hex
    user = User(
        id=user_id,
        name="Delete Me",
        email=f"del_{uuid4().hex[:6]}@example.com",
        password_hash="fake_hash",
    )

    doc_id = uuid4().hex
    conv_id = uuid4().hex
    msg_id = uuid4().hex
    task_id = uuid4().hex

    async with session_scope() as session:
        session.add(user)
        session.add(Document(id=doc_id, user_id=user_id, filename="d.pdf", original_filename="d.pdf", file_size=100))
        session.add(Conversation(id=conv_id, user_id=user_id, title="C"))
        session.add(ResearchTask(id=task_id, user_id=user_id, question="Q"))
        await session.flush()
        session.add(Message(id=msg_id, conversation_id=conv_id, role="user", content="M"))

    # Verify records exist
    async with session_scope() as session:
        assert await session.get(Document, doc_id) is not None
        assert await session.get(Conversation, conv_id) is not None
        assert await session.get(Message, msg_id) is not None
        assert await session.get(ResearchTask, task_id) is not None

        # Delete User
        u = await session.get(User, user_id)
        await session.delete(u)

    # Verify cascading deletion removed all related rows
    async with session_scope() as session:
        assert await session.get(Document, doc_id) is None
        assert await session.get(Conversation, conv_id) is None
        assert await session.get(Message, msg_id) is None
        assert await session.get(ResearchTask, task_id) is None


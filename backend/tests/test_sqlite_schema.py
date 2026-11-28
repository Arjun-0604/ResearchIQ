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
        assert uv_res.scalar() == 2, "PRAGMA user_version must be 2"

        # Check newly introduced columns in research_tasks
        pragma_tasks = await session.execute(text("PRAGMA table_info(research_tasks)"))
        task_cols = {row[1] for row in pragma_tasks.fetchall()}
        assert "model" in task_cols, "research_tasks must contain 'model' column"
        assert "temperature" in task_cols, "research_tasks must contain 'temperature' column"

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


@pytest.mark.anyio
async def test_sqlite_v1_to_v2_migration_and_idempotency():
    """
    Verifies that upgrading an authentic Version 1 database:
    1. Recreates an authentic V1 database using explicit DDL (lacking model and temperature).
    2. Verifies pre-migration state (PRAGMA user_version=1, no model/temperature, legacy record readable).
    3. Invokes the actual application migration mechanism (_migrate_sqlite_schema).
    4. Asserts post-migration state (PRAGMA user_version=2, model and temperature columns exist).
    5. Asserts legacy record was preserved intact with original field values.
    6. Asserts newly added columns have expected nullable behavior (nullable=True).
    7. Asserts idempotency when run a second time.
    Operates strictly in an isolated temporary directory outside the project repository.
    """
    import tempfile
    from pathlib import Path
    from sqlalchemy.ext.asyncio import create_async_engine
    from app.database.sqlite import _migrate_sqlite_schema

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_db_path = Path(tmp_dir) / "isolated_v1_migration_test.db"
        tmp_db_url = f"sqlite+aiosqlite:///{tmp_db_path.as_posix()}"
        iso_engine = create_async_engine(tmp_db_url)

        try:
            # 1. Create genuine V1 table using explicit historical DDL (no current ORM model)
            async with iso_engine.begin() as conn:
                await conn.execute(text("PRAGMA user_version = 1"))
                await conn.execute(text("""
                    CREATE TABLE research_tasks (
                        id VARCHAR(64) PRIMARY KEY,
                        user_id VARCHAR(64) NOT NULL,
                        question TEXT NOT NULL,
                        mode VARCHAR(50) NOT NULL,
                        status VARCHAR(50) NOT NULL,
                        step_index INTEGER NOT NULL,
                        current_step VARCHAR(255),
                        document_ids JSON NOT NULL,
                        sub_questions JSON NOT NULL,
                        document_results JSON NOT NULL,
                        web_results JSON NOT NULL,
                        final_answer TEXT,
                        citations JSON NOT NULL,
                        result JSON,
                        error TEXT,
                        error_message TEXT,
                        created_at TIMESTAMP NOT NULL,
                        updated_at TIMESTAMP NOT NULL
                    )
                """))
                # Insert representative legacy research task using strictly V1 columns
                await conn.execute(text("""
                    INSERT INTO research_tasks (
                        id, user_id, question, mode, status, step_index,
                        document_ids, sub_questions, document_results, web_results, citations,
                        created_at, updated_at
                    ) VALUES (
                        :id, 'user_v1_legacy', 'What is the quantum yield?', 'deep', 'completed', 3,
                        '[]', '[]', '[]', '[]', '[]',
                        '2026-01-01 12:00:00', '2026-01-01 12:00:00'
                    )
                """), {"id": "task_v1_legacy_001"})

            # 2. Assertions before migration
            async with iso_engine.connect() as conn:
                # PRAGMA user_version is 1
                uv = (await conn.execute(text("PRAGMA user_version"))).scalar()
                assert uv == 1, f"Expected initial user_version 1, got {uv}"

                # research_tasks table exists
                tbl_res = (await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='research_tasks'"))).scalar()
                assert tbl_res == "research_tasks", "research_tasks table must exist before migration"

                # Check columns: model and temperature must NOT exist in V1
                cols_res = await conn.execute(text("PRAGMA table_info(research_tasks)"))
                v1_cols = {row[1] for row in cols_res.fetchall()}
                assert "model" not in v1_cols, "V1 research_tasks table must NOT contain 'model'"
                assert "temperature" not in v1_cols, "V1 research_tasks table must NOT contain 'temperature'"

                # Inserted legacy record can be read
                legacy_rec = (await conn.execute(text("SELECT id, question, mode, status FROM research_tasks WHERE id='task_v1_legacy_001'"))).fetchone()
                assert legacy_rec is not None
                assert legacy_rec[0] == "task_v1_legacy_001"
                assert legacy_rec[1] == "What is the quantum yield?"
                assert legacy_rec[2] == "deep"
                assert legacy_rec[3] == "completed"

            # 3. Run real application migration
            async with iso_engine.begin() as conn:
                await _migrate_sqlite_schema(conn)

            # 4. Assertions after migration
            async with iso_engine.connect() as conn:
                # 1. PRAGMA user_version equals 2
                uv2 = (await conn.execute(text("PRAGMA user_version"))).scalar()
                assert uv2 == 2, f"Expected user_version 2 after migration, got {uv2}"

                # 2 & 3. model and temperature columns exist
                cols_res2 = await conn.execute(text("PRAGMA table_info(research_tasks)"))
                v2_col_info = {row[1]: row for row in cols_res2.fetchall()}
                assert "model" in v2_col_info, "'model' column must exist in research_tasks after migration"
                assert "temperature" in v2_col_info, "'temperature' column must exist in research_tasks after migration"

                # 6. Newly added columns have expected nullable behavior (nullable=True, notnull flag == 0)
                # PRAGMA table_info row format: (cid, name, type, notnull, dflt_value, pk)
                assert v2_col_info["model"][3] == 0, "'model' column must be nullable (notnull=0)"
                assert v2_col_info["temperature"][3] == 0, "'temperature' column must be nullable (notnull=0)"

                # 4 & 5. Original research-task record still exists and representative fields remain unchanged
                rec_after = (await conn.execute(text("SELECT id, question, mode, status, model, temperature FROM research_tasks WHERE id='task_v1_legacy_001'"))).fetchone()
                assert rec_after is not None, "Legacy record must be preserved after migration"
                assert rec_after[0] == "task_v1_legacy_001"
                assert rec_after[1] == "What is the quantum yield?"
                assert rec_after[2] == "deep"
                assert rec_after[3] == "completed"
                assert rec_after[4] is None, "Newly added 'model' column should be NULL for pre-existing row"
                assert rec_after[5] is None, "Newly added 'temperature' column should be NULL for pre-existing row"

            # 7. Migration can be run a second time safely without error (idempotency)
            async with iso_engine.begin() as conn:
                await _migrate_sqlite_schema(conn)

            # 8. Database remains at version 2 after second run with record intact
            async with iso_engine.connect() as conn:
                uv3 = (await conn.execute(text("PRAGMA user_version"))).scalar()
                assert uv3 == 2, f"Expected user_version to remain 2 after second migration run, got {uv3}"

                rec_after2 = (await conn.execute(text("SELECT id, question, status FROM research_tasks WHERE id='task_v1_legacy_001'"))).fetchone()
                assert rec_after2 is not None
                assert rec_after2[0] == "task_v1_legacy_001"

        finally:
            await iso_engine.dispose()

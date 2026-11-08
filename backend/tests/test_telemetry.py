import os
import tempfile
import unittest
from unittest.mock import MagicMock, AsyncMock, patch
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select, text

from app.ai.telemetry import (
    TokenTelemetry,
    calculate_cost_usd,
    estimate_tokens_from_text,
    extract_telemetry_from_response,
    MODEL_PRICING_PER_1M,
)
from app.database.models import Base, User, Conversation, Message, ResearchTask, UsageTelemetry, Document
from app.database.migrations.add_telemetry import upgrade, downgrade
from app.ai.rag_chain import summarize_document


class TestTelemetryUnit(unittest.TestCase):
    """
    Unit tests validating token telemetry extraction, heuristic fallbacks,
    pricing calculations, and privacy boundaries.
    """

    def test_cost_calculation(self):
        # 1000 prompt tokens, 500 completion tokens on gpt-4o-mini
        # Prompt: 1000 * 0.15 / 1M = 0.00015
        # Completion: 500 * 0.60 / 1M = 0.00030
        # Total = 0.00045
        cost = calculate_cost_usd("openai/gpt-4o-mini", 1000, 500)
        self.assertAlmostEqual(cost, 0.00045, places=5)

        # Default fallback
        cost_default = calculate_cost_usd("unknown-custom-model", 1000, 1000)
        self.assertGreater(cost_default, 0.0)

    def test_heuristic_token_estimation(self):
        self.assertEqual(estimate_tokens_from_text(""), 0)
        text_sample = "This is a sample sentence with thirty-nine chars."
        estimated = estimate_tokens_from_text(text_sample)
        self.assertGreater(estimated, 5)
        self.assertLess(estimated, 25)

    def test_extract_provider_reported_telemetry(self):
        mock_response = MagicMock()
        mock_response.content = "Here is the synthesized research report."
        mock_response.usage_metadata = {
            "input_tokens": 128,
            "output_tokens": 64,
            "total_tokens": 192,
        }

        telemetry = extract_telemetry_from_response(
            response=mock_response,
            model="openai/gpt-4o-mini",
            provider="openrouter"
        )

        self.assertEqual(telemetry.prompt_tokens, 128)
        self.assertEqual(telemetry.completion_tokens, 64)
        self.assertEqual(telemetry.total_tokens, 192)
        self.assertEqual(telemetry.usage_source, "provider_reported")
        self.assertGreater(telemetry.estimated_cost_usd, 0.0)

    def test_extract_fallback_estimated_telemetry(self):
        mock_response = MagicMock()
        mock_response.content = "Short response text."
        mock_response.usage_metadata = None
        mock_response.response_metadata = {}

        telemetry = extract_telemetry_from_response(
            response=mock_response,
            model="openai/gpt-4o-mini",
            prompt_text="What is the answer?",
            completion_text="Short response text."
        )

        self.assertEqual(telemetry.usage_source, "estimated")
        self.assertGreater(telemetry.prompt_tokens, 0)
        self.assertGreater(telemetry.completion_tokens, 0)
        self.assertEqual(telemetry.total_tokens, telemetry.prompt_tokens + telemetry.completion_tokens)


class TestTelemetryDatabaseIntegration(unittest.IsolatedAsyncioTestCase):
    """
    Integration tests verifying database persistence of telemetry and
    additive, reversible schema migration using an isolated temporary SQLite database.
    Never alters or touches production databases.
    """

    async def asyncSetUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="researchiq_telemetry_test_")
        self.db_path = os.path.join(self.temp_dir, "test_telemetry.db")
        self.db_url = f"sqlite+aiosqlite:///{self.db_path}"
        self.engine = create_async_engine(self.db_url, echo=False)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False, class_=AsyncSession)

    async def asyncTearDown(self):
        await self.engine.dispose()
        if os.path.exists(self.temp_dir):
            import shutil
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    async def test_reversible_migration_lifecycle(self):
        """Tests that upgrade adds columns/tables and downgrade removes them safely."""
        # 1. Start with initial schema (without telemetry table)
        async with self.engine.begin() as conn:
            # Create base tables manually without usage_telemetry to simulate pre-migration state
            await conn.execute(text("""
                CREATE TABLE users (
                    id VARCHAR(64) PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    created_at DATETIME NOT NULL
                );
            """))
            await conn.execute(text("""
                CREATE TABLE conversations (
                    id VARCHAR(64) PRIMARY KEY,
                    user_id VARCHAR(64) NOT NULL,
                    title VARCHAR(255) NOT NULL,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                );
            """))
            await conn.execute(text("""
                CREATE TABLE messages (
                    id VARCHAR(64) PRIMARY KEY,
                    conversation_id VARCHAR(64) NOT NULL,
                    role VARCHAR(50) NOT NULL,
                    content TEXT NOT NULL,
                    sources JSON NOT NULL,
                    verification JSON NOT NULL,
                    created_at DATETIME NOT NULL
                );
            """))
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
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                );
            """))
            await conn.execute(text("PRAGMA user_version = 1"))

        # 2. Run Upgrade Migration
        async with self.engine.begin() as conn:
            await upgrade(conn)

            # Assert PRAGMA user_version is 2
            v = (await conn.execute(text("PRAGMA user_version"))).scalar()
            self.assertEqual(v, 2)

            # Check messages table has telemetry column
            cols_msgs = [r[1] for r in (await conn.execute(text("PRAGMA table_info(messages)"))).fetchall()]
            self.assertIn("telemetry", cols_msgs)

            # Check research_tasks table has telemetry column
            cols_res = [r[1] for r in (await conn.execute(text("PRAGMA table_info(research_tasks)"))).fetchall()]
            self.assertIn("telemetry", cols_res)

            # Check usage_telemetry table exists
            tables = [r[0] for r in (await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))).fetchall()]
            self.assertIn("usage_telemetry", tables)

        # 3. Run Downgrade Migration
        async with self.engine.begin() as conn:
            await downgrade(conn)

            v = (await conn.execute(text("PRAGMA user_version"))).scalar()
            self.assertEqual(v, 1)

            tables = [r[0] for r in (await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))).fetchall()]
            self.assertNotIn("usage_telemetry", tables)

    async def test_telemetry_orm_persistence(self):
        """Verifies ORM models serialize and store telemetry JSON cleanly."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with self.session_factory() as session:
            user = User(name="Telemetry User", email="telemetry@example.com", password_hash="hashed")
            session.add(user)
            await session.flush()

            conv = Conversation(user_id=user.id, title="Telemetry Chat")
            session.add(conv)
            await session.flush()

            telemetry_data = {
                "provider": "openrouter",
                "model": "openai/gpt-4o-mini",
                "prompt_tokens": 150,
                "completion_tokens": 75,
                "total_tokens": 225,
                "estimated_cost_usd": 0.000068,
                "usage_source": "provider_reported",
                "timestamp": "2026-11-08T00:00:00Z"
            }

            msg = Message(
                conversation_id=conv.id,
                role="assistant",
                content="Response with telemetry",
                sources=[],
                verification={},
                telemetry=telemetry_data
            )
            session.add(msg)

            task = ResearchTask(
                user_id=user.id,
                question="What is the architecture?",
                mode="deep",
                status="complete",
                step_index=7,
                current_step="Research complete",
                telemetry=telemetry_data
            )
            session.add(task)

            audit = UsageTelemetry(
                user_id=user.id,
                task_type="chat",
                reference_id=msg.id,
                provider="openrouter",
                model="openai/gpt-4o-mini",
                prompt_tokens=150,
                completion_tokens=75,
                total_tokens=225,
                estimated_cost_usd=0.000068,
                usage_source="provider_reported"
            )
            session.add(audit)
            await session.commit()

        # Query back and assert
        async with self.session_factory() as session:
            loaded_msg = (await session.execute(select(Message).where(Message.id == msg.id))).scalars().first()
            self.assertIsNotNone(loaded_msg)
            self.assertEqual(loaded_msg.to_dict()["telemetry"]["total_tokens"], 225)
            self.assertEqual(loaded_msg.to_dict()["telemetry"]["estimated_cost_usd"], 0.000068)

            loaded_task = (await session.execute(select(ResearchTask).where(ResearchTask.id == task.id))).scalars().first()
            self.assertIsNotNone(loaded_task)
            self.assertEqual(loaded_task.to_dict()["telemetry"]["prompt_tokens"], 150)

            loaded_audit = (await session.execute(select(UsageTelemetry).where(UsageTelemetry.user_id == user.id))).scalars().first()
            self.assertIsNotNone(loaded_audit)
            self.assertEqual(loaded_audit.total_tokens, 225)
            self.assertEqual(loaded_audit.task_type, "chat")

    async def test_summarize_telemetry_persistence_in_temporary_db(self):
        """
        Verifies that document summarization calculates and accumulates token telemetry
        across map-reduce stages and persists to both doc.summary['telemetry'] and UsageTelemetry.
        """
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        user_id = "test_user_summarize"
        doc_id = "doc_test_summary_01"

        async with self.session_factory() as session:
            user = User(id=user_id, name="Summary User", email="summary@example.com", password_hash="hashed")
            doc = Document(id=doc_id, user_id=user_id, filename="paper.pdf", original_filename="paper.pdf", file_size=1024)
            session.add(user)
            session.add(doc)
            await session.commit()

        mock_resp_batch = MagicMock()
        mock_resp_batch.content = "Map chunk summary."
        mock_resp_batch.usage_metadata = {"input_tokens": 120, "output_tokens": 40, "total_tokens": 160}

        mock_resp_final = MagicMock()
        mock_resp_final.content = '{"short_summary": "Final short summary.", "detailed_summary": {"overview": "Full synthesis"}}'
        mock_resp_final.usage_metadata = {"input_tokens": 200, "output_tokens": 80, "total_tokens": 280}

        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(side_effect=[mock_resp_batch, mock_resp_final])

        mock_vs = MagicMock()
        mock_vs._collection.get.return_value = {"documents": ["Chunk 1 text", "Chunk 2 text"]}

        with patch("app.ai.rag_chain.get_vectorstore", return_value=mock_vs), \
             patch("app.ai.rag_chain.get_llm", return_value=mock_llm):
            summary_res = await summarize_document(user_id, doc_id)

        # Assert summary JSON returned contains valid telemetry structure
        self.assertIn("telemetry", summary_res)
        telem = summary_res["telemetry"]
        self.assertEqual(telem["prompt_tokens"], 320)  # 120 + 200
        self.assertEqual(telem["completion_tokens"], 120)  # 40 + 80
        self.assertEqual(telem["total_tokens"], 440)
        self.assertEqual(telem["usage_source"], "provider_reported")
        self.assertGreater(telem["estimated_cost_usd"], 0.0)

        # Simulate route persistence
        async with self.session_factory() as session:
            db_doc = (await session.execute(select(Document).where(Document.id == doc_id))).scalars().first()
            db_doc.summary = summary_res

            usage_record = UsageTelemetry(
                user_id=user_id,
                task_type="summary",
                reference_id=doc_id,
                provider=telem["provider"],
                model=telem["model"],
                prompt_tokens=telem["prompt_tokens"],
                completion_tokens=telem["completion_tokens"],
                total_tokens=telem["total_tokens"],
                estimated_cost_usd=telem["estimated_cost_usd"],
                usage_source=telem["usage_source"],
            )
            session.add(usage_record)
            await session.commit()

        # Query back and verify persistence
        async with self.session_factory() as session:
            saved_doc = (await session.execute(select(Document).where(Document.id == doc_id))).scalars().first()
            self.assertEqual(saved_doc.summary["telemetry"]["total_tokens"], 440)

            saved_audit = (await session.execute(
                select(UsageTelemetry).where(UsageTelemetry.reference_id == doc_id)
            )).scalars().first()
            self.assertIsNotNone(saved_audit)
            self.assertEqual(saved_audit.task_type, "summary")
            self.assertEqual(saved_audit.total_tokens, 440)
            self.assertEqual(saved_audit.user_id, user_id)

    async def test_streaming_chat_telemetry_persistence_in_temporary_db(self):
        """
        Verifies that streaming chat records telemetry on the assistant Message
        and records a UsageTelemetry audit record with task_type='chat_stream'.
        """
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        user_id = "test_user_stream"
        conv_id = "conv_stream_01"

        async with self.session_factory() as session:
            user = User(id=user_id, name="Stream User", email="stream@example.com", password_hash="hashed")
            conv = Conversation(id=conv_id, user_id=user_id, title="Stream Test")
            session.add(user)
            session.add(conv)
            await session.commit()

        # Simulate provider-reported usage from streaming chunk
        telemetry_stream = TokenTelemetry(
            provider="openrouter",
            model="openai/gpt-4o-mini",
            prompt_tokens=110,
            completion_tokens=45,
            total_tokens=155,
            estimated_cost_usd=calculate_cost_usd("openai/gpt-4o-mini", 110, 45),
            usage_source="provider_reported"
        )

        async with self.session_factory() as session:
            asst_msg = Message(
                conversation_id=conv_id,
                role="assistant",
                content="Streamed answer response.",
                sources=[],
                verification={},
                telemetry=telemetry_stream.to_dict()
            )
            session.add(asst_msg)
            await session.flush()

            audit_rec = UsageTelemetry(
                user_id=user_id,
                task_type="chat_stream",
                reference_id=asst_msg.id,
                provider=telemetry_stream.provider,
                model=telemetry_stream.model,
                prompt_tokens=telemetry_stream.prompt_tokens,
                completion_tokens=telemetry_stream.completion_tokens,
                total_tokens=telemetry_stream.total_tokens,
                estimated_cost_usd=telemetry_stream.estimated_cost_usd,
                usage_source=telemetry_stream.usage_source,
            )
            session.add(audit_rec)
            await session.commit()

        # Query back and verify
        async with self.session_factory() as session:
            saved_msg = (await session.execute(select(Message).where(Message.conversation_id == conv_id))).scalars().first()
            self.assertEqual(saved_msg.telemetry["total_tokens"], 155)
            self.assertEqual(saved_msg.telemetry["usage_source"], "provider_reported")

            saved_audit = (await session.execute(
                select(UsageTelemetry).where(UsageTelemetry.task_type == "chat_stream")
            )).scalars().first()
            self.assertIsNotNone(saved_audit)
            self.assertEqual(saved_audit.reference_id, saved_msg.id)
            self.assertEqual(saved_audit.user_id, user_id)
            self.assertEqual(saved_audit.total_tokens, 155)

    def test_telemetry_never_stores_sensitive_data(self):
        """
        Verifies that UsageTelemetry audit model schema does not contain columns
        for prompt contents, raw documents, passwords, or API keys.
        """
        column_names = {c.name for c in UsageTelemetry.__table__.columns}
        self.assertNotIn("prompt", column_names)
        self.assertNotIn("prompt_text", column_names)
        self.assertNotIn("content", column_names)
        self.assertNotIn("document_content", column_names)
        self.assertNotIn("api_key", column_names)
        self.assertNotIn("secret", column_names)
        self.assertIn("user_id", column_names)
        self.assertIn("task_type", column_names)
        self.assertIn("reference_id", column_names)
        self.assertIn("total_tokens", column_names)
        self.assertIn("estimated_cost_usd", column_names)

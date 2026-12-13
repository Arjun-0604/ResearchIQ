import asyncio
import os
import tempfile
import unittest
from unittest.mock import patch, AsyncMock
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select

from app.database.models import Base, User, ResearchTask
from app.services import research_service
from fastapi import HTTPException


class TestTaskCancellationAndLifecycle(unittest.IsolatedAsyncioTestCase):
    """
    Validates background task cancellation semantics (Audit Finding F-05):
    - Explicit cancellation via cancel_research_task
    - Resource cleanup on cancellation
    - Reconnect-and-resume semantics (disconnecting listener does not abort background task)
    - Multi-tenant authorization on cancellation
    """

    async def asyncSetUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="researchiq_cancel_test_")
        self.db_path = os.path.join(self.temp_dir, "cancel_test.db")
        self.db_url = f"sqlite+aiosqlite:///{self.db_path}"
        self.engine = create_async_engine(self.db_url, echo=False)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False, class_=AsyncSession)

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        # Patch sqlite session_scope to use this isolated test database
        from contextlib import asynccontextmanager
        @asynccontextmanager
        async def mock_session_scope():
            async with self.session_factory() as session:
                try:
                    yield session
                    await session.commit()
                except Exception:
                    await session.rollback()
                    raise

        self.session_patch = patch("app.services.research_service.session_scope", mock_session_scope)
        self.session_patch.start()

        # Create two test users with valid test_ IDs
        async with self.session_factory() as session:
            self.user1 = User(id="test_user_cancel_1", name="User 1", email="user1@example.com", password_hash="hash")
            self.user2 = User(id="test_user_cancel_2", name="User 2", email="user2@example.com", password_hash="hash")
            session.add_all([self.user1, self.user2])
            await session.commit()

    async def asyncTearDown(self):
        self.session_patch.stop()
        await self.engine.dispose()
        if os.path.exists(self.temp_dir):
            import shutil
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    async def test_explicit_task_cancellation(self):
        """Tests that an active task can be cancelled, updating status and notifying listeners."""
        # Mock long-running graph.run_research
        async def mock_long_research(*args, **kwargs):
            await asyncio.sleep(10.0)
            return {"executive_summary": "Done"}

        with patch("app.ai.graph.run_research", side_effect=mock_long_research):
            task_dict = await research_service.start_research(
                user_id=self.user1.id,
                question="Long running query",
                document_ids=[],
                mode="deep"
            )
            task_id = task_dict["id"]

            # Register listener queue
            queue = research_service.register_task_listener(task_id)

            # Confirm task is recorded in _running_jobs
            self.assertIn(task_id, research_service._running_jobs)

            # Cancel task
            cancel_result = await research_service.cancel_research_task(task_id, self.user1.id)
            self.assertEqual(cancel_result["status"], "cancelled")

            # Check listener received cancellation event
            event = await asyncio.wait_for(queue.get(), timeout=2.0)
            self.assertEqual(event.get("status"), "cancelled")

            research_service.unregister_task_listener(task_id, queue)

            # Verify SQLite status was updated to cancelled
            async with self.session_factory() as session:
                t = (await session.execute(select(ResearchTask).where(ResearchTask.id == task_id))).scalars().first()
                self.assertIsNotNone(t)
                self.assertEqual(t.status, "cancelled")

    async def test_cancel_authorization_idor_protection(self):
        """Tests that User 2 cannot cancel User 1's research task."""
        async def mock_long_research(*args, **kwargs):
            await asyncio.sleep(5.0)
            return {}

        with patch("app.ai.graph.run_research", side_effect=mock_long_research):
            task_dict = await research_service.start_research(
                user_id=self.user1.id,
                question="Private query",
                document_ids=[],
                mode="deep"
            )
            task_id = task_dict["id"]

            # User 2 attempts to cancel User 1's task -> must raise 403 Forbidden
            with self.assertRaises(HTTPException) as ctx:
                await research_service.cancel_research_task(task_id, self.user2.id)
            self.assertEqual(ctx.exception.status_code, 403)

            # Clean up task
            await research_service.cancel_research_task(task_id, self.user1.id)

    async def test_listener_disconnect_preserves_background_task(self):
        """
        Audit Finding F-05:
        Disconnecting an SSE listener does NOT abort the background task.
        The task must continue to execute and persist its result.
        """
        async def mock_fast_research(*args, **kwargs):
            await asyncio.sleep(0.2)
            return {
                "executive_summary": "Autonomous background result",
                "detailed_analysis": "Completed without active listener"
            }

        with patch("app.ai.graph.run_research", side_effect=mock_fast_research):
            task_dict = await research_service.start_research(
                user_id=self.user1.id,
                question="Background resilience test",
                document_ids=[],
                mode="deep"
            )
            task_id = task_dict["id"]

            # Connect listener then immediately disconnect
            queue = research_service.register_task_listener(task_id)
            research_service.unregister_task_listener(task_id, queue)

            # Wait for background task to complete autonomously
            await asyncio.sleep(0.6)

            # Verify SQLite task reached complete status
            async with self.session_factory() as session:
                t = (await session.execute(select(ResearchTask).where(ResearchTask.id == task_id))).scalars().first()
                self.assertIsNotNone(t)
                self.assertEqual(t.status, "complete")
                self.assertEqual(t.final_answer, "Autonomous background result")

    async def test_sse_stream_terminates_on_cancelled_state(self):
        """
        BUG-03 regression:
        SSE /events stream must emit 'done' and terminate cleanly when a task is
        already 'cancelled' or transitions to 'cancelled' mid-stream.
        """
        from app.routes.research import get_research_events

        async def mock_slow_research(*args, **kwargs):
            await asyncio.sleep(5)
            return {}

        with patch("app.ai.graph.run_research", side_effect=mock_slow_research):
            task_dict = await research_service.start_research(
                user_id=self.user1.id,
                question="SSE cancel stream test",
                document_ids=[],
                mode="deep"
            )
            task_id = task_dict["id"]

            # 1. Mid-stream cancellation terminates generator
            response = await get_research_events(task_id, {"id": self.user1.id})

            async def _cancel_soon():
                await asyncio.sleep(0.15)
                await research_service.cancel_research_task(task_id, self.user1.id)

            canceller = asyncio.create_task(_cancel_soon())
            events = []
            async for chunk in response.body_iterator:
                events.append(chunk if isinstance(chunk, str) else chunk.decode())
            await canceller

            joined = "".join(events)
            self.assertIn("event: done", joined)
            self.assertIn('"status": "cancelled"', joined)

            # 2. Connecting to an already-cancelled task terminates immediately
            response_after = await get_research_events(task_id, {"id": self.user1.id})
            events_after = []
            async for chunk in response_after.body_iterator:
                events_after.append(chunk if isinstance(chunk, str) else chunk.decode())

            joined_after = "".join(events_after)
            self.assertIn("event: done", joined_after)
            self.assertIn('"status": "cancelled"', joined_after)

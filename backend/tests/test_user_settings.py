import os
import sys
import asyncio
import pytest
from uuid import uuid4
from unittest.mock import patch, MagicMock, AsyncMock
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.main import app
from app.database.sqlite import init_db, session_scope, _migrate_sqlite_schema
from app.database.models import User, UserSettings, ResearchTask
from app.services import research_service
from app.services.auth_service import (
    register_user,
    get_or_create_user_settings,
    get_user_llm_preferences,
)
from app.middleware.security import reset_rate_limits
from app.schemas.auth import RegisterRequest
from app.ai import rag_chain
from app.ai.rag_chain import handle_rag_llm_exception, DocumentSummaryError
from app.ai import graph


@pytest.fixture(autouse=True)
def reset_rate_limit_state():
    reset_rate_limits()
    yield
    reset_rate_limits()


@pytest.mark.anyio
async def test_registration_creates_default_user_settings():
    """Verify that user registration automatically and atomically creates default UserSettings."""
    await init_db(force_reconnect=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        test_email = f"settings_test_{uuid4().hex[:8]}@example.com"
        password = "Password123!"
        reg_res = await client.post("/api/auth/register", json={
            "name": "Settings Tester",
            "email": test_email,
            "password": password
        })
        assert reg_res.status_code == 200
        user_data = reg_res.json()
        user_id = user_data["id"]

        # Check DB directly
        async with session_scope() as session:
            res = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
            settings_row = res.scalars().first()
            assert settings_row is not None
            assert settings_row.default_model == "openai/gpt-4o-mini"
            assert settings_row.default_temperature == 0.2
            assert settings_row.created_at is not None
            assert settings_row.updated_at is not None

        # Check GET /api/auth/settings via API
        login_res = await client.post("/api/auth/login", json={"email": test_email, "password": password})
        assert login_res.status_code == 200
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        get_res = await client.get("/api/auth/settings", headers=headers)
        assert get_res.status_code == 200
        settings_data = get_res.json()
        assert settings_data["default_model"] == "openai/gpt-4o-mini"
        assert settings_data["default_temperature"] == 0.2
        assert settings_data["user_id"] == user_id


@pytest.mark.anyio
async def test_legacy_user_savepoint_fallback():
    """Verify that a legacy user without a UserSettings row is gracefully initialized on first access."""
    await init_db(force_reconnect=True)
    user_id = uuid4().hex
    test_email = f"legacy_{uuid4().hex[:8]}@example.com"

    # Insert user directly without UserSettings
    async with session_scope() as session:
        user = User(
            id=user_id,
            name="Legacy User",
            email=test_email,
            password_hash="fakehash"
        )
        session.add(user)

    # Calling get_user_llm_preferences should return defaults and insert row
    prefs = await get_user_llm_preferences(user_id)
    assert prefs["model"] == "openai/gpt-4o-mini"
    assert prefs["temperature"] == 0.2

    # Verify row was created
    async with session_scope() as session:
        res = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
        row = res.scalars().first()
        assert row is not None
        assert row.default_model == "openai/gpt-4o-mini"
        assert row.default_temperature == 0.2


@pytest.mark.anyio
async def test_concurrent_settings_retrieval_idempotency():
    """Verify that get_or_create_user_settings is idempotent and returns the same row."""
    await init_db(force_reconnect=True)
    user_id = uuid4().hex
    test_email = f"concurrent_{uuid4().hex[:8]}@example.com"

    async with session_scope() as session:
        user = User(
            id=user_id,
            name="Concurrent User",
            email=test_email,
            password_hash="fakehash"
        )
        session.add(user)

    # First call creates the row
    first = await get_or_create_user_settings(user_id)
    assert first["default_model"] == "openai/gpt-4o-mini"
    assert first["default_temperature"] == 0.2

    # Subsequent calls retrieve the existing row (idempotency)
    second = await get_or_create_user_settings(user_id)
    assert second["id"] == first["id"]
    assert second["default_model"] == first["default_model"]
    assert second["default_temperature"] == first["default_temperature"]

    # Verify only 1 row exists in DB
    async with session_scope() as session:
        res = await session.execute(select(UserSettings).where(UserSettings.user_id == user_id))
        rows = res.scalars().all()
        assert len(rows) == 1


@pytest.mark.anyio
async def test_update_user_settings_full_and_partial():
    """Verify PUT /api/auth/settings works for full and partial updates."""
    await init_db(force_reconnect=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        test_email = f"update_{uuid4().hex[:8]}@example.com"
        password = "Password123!"
        await client.post("/api/auth/register", json={
            "name": "Update Tester",
            "email": test_email,
            "password": password
        })
        login_res = await client.post("/api/auth/login", json={"email": test_email, "password": password})
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        # Full update
        put_res = await client.put("/api/auth/settings", headers=headers, json={
            "default_model": "anthropic/claude-3.5-haiku",
            "default_temperature": 0.7
        })
        assert put_res.status_code == 200
        data = put_res.json()
        assert data["default_model"] == "anthropic/claude-3.5-haiku"
        assert data["default_temperature"] == 0.7

        # Partial update (temperature only)
        put_partial = await client.put("/api/auth/settings", headers=headers, json={
            "default_temperature": 0.5
        })
        assert put_partial.status_code == 200
        pdata = put_partial.json()
        assert pdata["default_model"] == "anthropic/claude-3.5-haiku"
        assert pdata["default_temperature"] == 0.5

        # Partial update (model only)
        put_model = await client.put("/api/auth/settings", headers=headers, json={
            "default_model": "meta-llama/llama-3.3-70b-instruct"
        })
        assert put_model.status_code == 200
        mdata = put_model.json()
        assert mdata["default_model"] == "meta-llama/llama-3.3-70b-instruct"
        assert mdata["default_temperature"] == 0.5


@pytest.mark.anyio
async def test_validation_bounds_and_whitelist():
    """Verify strict validation rejecting non-whitelisted models and out-of-bound temperatures."""
    await init_db(force_reconnect=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        test_email = f"val_{uuid4().hex[:8]}@example.com"
        password = "Password123!"
        await client.post("/api/auth/register", json={
            "name": "Validation Tester",
            "email": test_email,
            "password": password
        })
        login_res = await client.post("/api/auth/login", json={"email": test_email, "password": password})
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        # Invalid model
        bad_model_res = await client.put("/api/auth/settings", headers=headers, json={
            "default_model": "invalid/unsupported-model"
        })
        assert bad_model_res.status_code == 422

        # Temperature < 0.0
        neg_temp_res = await client.put("/api/auth/settings", headers=headers, json={
            "default_temperature": -0.1
        })
        assert neg_temp_res.status_code == 422

        # Temperature > 1.0
        high_temp_res = await client.put("/api/auth/settings", headers=headers, json={
            "default_temperature": 1.1
        })
        assert high_temp_res.status_code == 422


@pytest.mark.anyio
async def test_user_settings_isolation():
    """Verify complete isolation between different users' settings."""
    await init_db(force_reconnect=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Register User A
        email_a = f"usera_{uuid4().hex[:8]}@example.com"
        await client.post("/api/auth/register", json={"name": "User A", "email": email_a, "password": "Password123!"})
        login_a = await client.post("/api/auth/login", json={"email": email_a, "password": "Password123!"})
        headers_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}

        # Register User B
        email_b = f"userb_{uuid4().hex[:8]}@example.com"
        await client.post("/api/auth/register", json={"name": "User B", "email": email_b, "password": "Password123!"})
        login_b = await client.post("/api/auth/login", json={"email": email_b, "password": "Password123!"})
        headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

        # User A updates settings
        await client.put("/api/auth/settings", headers=headers_a, json={
            "default_model": "anthropic/claude-3.5-haiku",
            "default_temperature": 0.8
        })

        # User B's settings remain default
        res_b = await client.get("/api/auth/settings", headers=headers_b)
        assert res_b.json()["default_model"] == "openai/gpt-4o-mini"
        assert res_b.json()["default_temperature"] == 0.2

        # User B updates settings
        await client.put("/api/auth/settings", headers=headers_b, json={
            "default_model": "meta-llama/llama-3.3-70b-instruct",
            "default_temperature": 0.4
        })

        # User A's settings are unaffected
        res_a = await client.get("/api/auth/settings", headers=headers_a)
        assert res_a.json()["default_model"] == "anthropic/claude-3.5-haiku"
        assert res_a.json()["default_temperature"] == 0.8


@pytest.mark.anyio
async def test_account_deletion_cascades_settings():
    """Verify that deleting an account removes the associated UserSettings record."""
    await init_db(force_reconnect=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        email = f"delete_{uuid4().hex[:8]}@example.com"
        reg_res = await client.post("/api/auth/register", json={"name": "Delete Tester", "email": email, "password": "Password123!"})
        assert reg_res.status_code == 200
        user_id = reg_res.json()["id"]
        login_res = await client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        with patch("app.services.auth_service.retriever.delete_user_collection"):
            del_res = await client.delete("/api/auth/account", headers=headers)
            assert del_res.status_code == 200

        async with session_scope() as session:
            settings_check = (await session.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )).scalars().first()
            assert settings_check is None


@pytest.mark.anyio
async def test_workflow_preference_propagation():
    """Verify that saved preferences are propagated to get_llm in all workflows."""
    await init_db(force_reconnect=True)

    # 1. Ask question (Chat)
    with patch("app.ai.rag_chain.get_llm") as mock_get_llm, \
         patch("app.ai.rag_chain.async_search", new_callable=AsyncMock) as mock_search, \
         patch("app.ai.rag_chain.verify_answer_citations") as mock_verify:

        mock_chunk = MagicMock()
        mock_chunk.page_content = "Attention is all you need."
        mock_chunk.metadata = {"relevance_score": 0.95, "document_id": "doc1", "page": 1}
        mock_search.return_value = [mock_chunk]

        mock_response = MagicMock()
        mock_response.content = "Answer with citation [Doc: doc.pdf, Page: 1]"
        mock_response.response_metadata = {}
        mock_llm_inst = AsyncMock()
        mock_llm_inst.ainvoke.return_value = mock_response
        mock_get_llm.return_value = mock_llm_inst

        mock_verify.return_value = {"verified": True, "verification_score": 1.0, "claims": []}

        await rag_chain.ask_question(
            user_id="user123",
            question="What is attention?",
            model="anthropic/claude-3.5-haiku",
            temperature=0.8
        )

        mock_get_llm.assert_called_with(model="anthropic/claude-3.5-haiku", temperature=0.8)

    # 2. Summarize document
    with patch("app.ai.rag_chain.get_llm") as mock_get_llm, \
         patch("app.ai.rag_chain.get_vectorstore") as mock_vs:

        mock_collection = MagicMock()
        mock_collection.get.return_value = {"documents": ["Chunk 1", "Chunk 2"]}
        mock_vs.return_value._collection = mock_collection

        mock_llm_inst = AsyncMock()
        mock_res = MagicMock()
        mock_res.content = '{"title": "Test Summary", "executive_summary": "Summary content"}'
        mock_res.response_metadata = {}
        mock_llm_inst.ainvoke.return_value = mock_res
        mock_get_llm.return_value = mock_llm_inst

        await rag_chain.summarize_document(
            user_id="user123",
            document_id="doc1",
            model="meta-llama/llama-3.3-70b-instruct",
            temperature=0.5
        )

        mock_get_llm.assert_called_with(model="meta-llama/llama-3.3-70b-instruct", temperature=0.5)

    # 3. Compare documents
    with patch("app.ai.rag_chain.get_llm") as mock_get_llm, \
         patch("app.ai.rag_chain.get_vectorstore") as mock_vs:

        mock_collection = MagicMock()
        mock_collection.get.return_value = {"documents": ["Chunk A", "Chunk B"]}
        mock_vs.return_value._collection = mock_collection

        mock_llm_inst = AsyncMock()
        mock_res = MagicMock()
        mock_res.content = '{"overview": "Comparison"}'
        mock_llm_inst.ainvoke.return_value = mock_res
        mock_get_llm.return_value = mock_llm_inst

        await rag_chain.compare_documents(
            user_id="user123",
            document_ids=["doc1", "doc2"],
            model="anthropic/claude-3.5-haiku",
            temperature=0.6
        )

        mock_get_llm.assert_called_with(model="anthropic/claude-3.5-haiku", temperature=0.6)

    # 4. LangGraph Research: analyze_query pinned to 0.0, generate_answer uses user settings
    with patch("app.ai.graph.get_llm") as mock_graph_get_llm:
        mock_llm_inst = AsyncMock()
        mock_res = MagicMock()
        mock_res.content = '{"route": "documents", "is_complex": false, "sub_questions": []}'
        mock_llm_inst.ainvoke.return_value = mock_res
        mock_graph_get_llm.return_value = mock_llm_inst

        state: graph.ResearchState = {
            "question": "What is quantum computing?",
            "model": "anthropic/claude-3.5-haiku",
            "temperature": 0.7
        }

        # analyze_query should be pinned to 0.0
        await graph.analyze_query(state)
        mock_graph_get_llm.assert_called_with(model="anthropic/claude-3.5-haiku", temperature=0.0)

        # generate_answer should use user temperature 0.7
        mock_ans_res = MagicMock()
        mock_ans_res.content = '{"title": "Report", "executive_summary": "Details"}'
        mock_llm_inst.ainvoke.return_value = mock_ans_res
        await graph.generate_answer(state)
        mock_graph_get_llm.assert_called_with(model="anthropic/claude-3.5-haiku", temperature=0.7)


@pytest.mark.anyio
async def test_research_settings_snapshot_preservation():
    """Verify task submitted with settings A retains settings A after user updates settings to B."""
    await init_db(force_reconnect=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        test_email = f"snapshot_{uuid4().hex[:8]}@example.com"
        password = "Password123!"
        reg_res = await client.post("/api/auth/register", json={
            "name": "Snapshot User",
            "email": test_email,
            "password": password
        })
        assert reg_res.status_code == 200
        user_id = reg_res.json()["id"]

        login_res = await client.post("/api/auth/login", json={"email": test_email, "password": password})
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        # Update settings to Settings A
        await client.put("/api/auth/settings", headers=headers, json={
            "default_model": "anthropic/claude-3.5-haiku",
            "default_temperature": 0.7
        })

        # Submit research task (mocking _execute_research_job so background task does not run real LLM)
        with patch("app.services.research_service._execute_research_job", new_callable=AsyncMock) as mock_exec:
            res = await client.post("/api/research/", headers=headers, json={
                "question": "Research quantum error correction",
                "document_ids": [],
                "mode": "deep"
            })
            assert res.status_code == 200
            task_data = res.json()
            task_id = task_data["id"]
            assert task_data["model"] == "anthropic/claude-3.5-haiku"
            assert task_data["temperature"] == 0.7

            # Verify mock was called with snapshot
            mock_exec.assert_called_once()
            call_kwargs = mock_exec.call_args.kwargs
            assert call_kwargs["model"] == "anthropic/claude-3.5-haiku"
            assert call_kwargs["temperature"] == 0.7

        # User updates settings to Settings B
        await client.put("/api/auth/settings", headers=headers, json={
            "default_model": "meta-llama/llama-3.3-70b-instruct",
            "default_temperature": 0.4
        })

        # Verify task in DB still holds Settings A snapshot
        async with session_scope() as session:
            t = (await session.execute(select(ResearchTask).where(ResearchTask.id == task_id))).scalars().first()
            assert t is not None
            assert t.model == "anthropic/claude-3.5-haiku"
            assert t.temperature == 0.7


@pytest.mark.anyio
async def test_research_execution_uses_snapshot():
    """Verify _execute_research_job passes snapshotted settings to graph.run_research even if user preferences changed."""
    await init_db(force_reconnect=True)
    user_id = uuid4().hex
    task_id = uuid4().hex
    question = "Investigate scalable transformer architectures"

    # Create task and user in DB
    async with session_scope() as session:
        user = User(id=user_id, name="Exec User", email=f"exec_{user_id[:8]}@example.com", password_hash="dummy")
        session.add(user)
        # User settings in DB set to meta-llama
        settings_obj = UserSettings(user_id=user_id, default_model="meta-llama/llama-3.3-70b-instruct", default_temperature=0.3)
        session.add(settings_obj)
        task = ResearchTask(
            id=task_id,
            user_id=user_id,
            question=question,
            mode="deep",
            model="anthropic/claude-3.5-haiku",
            temperature=0.8,
            status="running"
        )
        session.add(task)

    # Execute research job with snapshotted model/temperature (anthropic / 0.8)
    with patch("app.ai.graph.run_research", new_callable=AsyncMock) as mock_run_research:
        mock_run_research.return_value = {
            "sub_questions": ["What is attention?"],
            "executive_summary": "Transformers scale with attention.",
            "sources": [],
            "telemetry": None
        }

        await research_service._execute_research_job(
            task_id_str=task_id,
            question=question,
            user_id=user_id,
            document_ids=[],
            model="anthropic/claude-3.5-haiku",
            temperature=0.8
        )

        # Assert graph.run_research was called with snapshotted settings, NOT DB settings
        mock_run_research.assert_called_once()
        assert mock_run_research.call_args.kwargs["model"] == "anthropic/claude-3.5-haiku"
        assert mock_run_research.call_args.kwargs["temperature"] == 0.8


@pytest.mark.anyio
async def test_new_task_uses_updated_settings():
    """Verify sequential tasks capture independent snapshots corresponding to the user's settings at submission time."""
    await init_db(force_reconnect=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        email = f"multi_{uuid4().hex[:8]}@example.com"
        reg_res = await client.post("/api/auth/register", json={"name": "Multi Task", "email": email, "password": "Password123!"})
        login_res = await client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        # Task 1 submitted with default settings (openai / 0.2)
        with patch("app.services.research_service._execute_research_job", new_callable=AsyncMock):
            res1 = await client.post("/api/research/", headers=headers, json={"question": "Task 1", "document_ids": []})
            assert res1.status_code == 200
            t1_id = res1.json()["id"]
            assert res1.json()["model"] == "openai/gpt-4o-mini"
            assert res1.json()["temperature"] == 0.2

        # Update settings to Claude 3.5 Haiku / 0.9
        await client.put("/api/auth/settings", headers=headers, json={
            "default_model": "anthropic/claude-3.5-haiku",
            "default_temperature": 0.9
        })

        # Task 2 submitted with new settings
        with patch("app.services.research_service._execute_research_job", new_callable=AsyncMock):
            res2 = await client.post("/api/research/", headers=headers, json={"question": "Task 2", "document_ids": []})
            assert res2.status_code == 200
            t2_id = res2.json()["id"]
            assert res2.json()["model"] == "anthropic/claude-3.5-haiku"
            assert res2.json()["temperature"] == 0.9

        # Verify DB holds both independent snapshots
        async with session_scope() as session:
            t1 = (await session.execute(select(ResearchTask).where(ResearchTask.id == t1_id))).scalars().first()
            t2 = (await session.execute(select(ResearchTask).where(ResearchTask.id == t2_id))).scalars().first()
            assert t1.model == "openai/gpt-4o-mini"
            assert t1.temperature == 0.2
            assert t2.model == "anthropic/claude-3.5-haiku"
            assert t2.temperature == 0.9


@pytest.mark.anyio
async def test_legacy_task_compatibility():
    """Verify legacy tasks with NULL model and temperature execute safely using default preferences."""
    await init_db(force_reconnect=True)
    user_id = uuid4().hex
    task_id = uuid4().hex
    question = "Legacy question without snapshot"

    async with session_scope() as session:
        user = User(id=user_id, name="Legacy User", email=f"legacy_{user_id[:8]}@example.com", password_hash="dummy")
        session.add(user)
        # Legacy task with None for model and temperature
        task = ResearchTask(
            id=task_id,
            user_id=user_id,
            question=question,
            mode="deep",
            model=None,
            temperature=None,
            status="running"
        )
        session.add(task)

    # Check to_dict() handling of None values
    task_dict = task.to_dict()
    assert task_dict["model"] is None
    assert task_dict["temperature"] is None

    # Execute legacy job with model=None, temperature=None
    with patch("app.ai.graph.run_research", new_callable=AsyncMock) as mock_run_research:
        mock_run_research.return_value = {
            "sub_questions": [],
            "executive_summary": "Legacy report summary",
            "sources": [],
            "telemetry": None
        }

        await research_service._execute_research_job(
            task_id_str=task_id,
            question=question,
            user_id=user_id,
            document_ids=[],
            model=None,
            temperature=None
        )

        mock_run_research.assert_called_once()
        # Fallback resolves from default user preferences
        assert mock_run_research.call_args.kwargs["model"] == "openai/gpt-4o-mini"
        assert mock_run_research.call_args.kwargs["temperature"] == 0.2


def test_model_specific_rag_error_citation():
    """Verify handle_rag_llm_exception includes the requested model name when OpenRouter returns 404."""
    class NotFoundError(Exception):
        pass

    exc = NotFoundError("Error code: 404 - {'error': {'message': 'Model not found'}}")
    target_model = "meta-llama/llama-3.3-70b-instruct"

    rag_err = handle_rag_llm_exception(exc, action_name="summarization", model=target_model)

    assert isinstance(rag_err, DocumentSummaryError)
    assert rag_err.status_code == 404
    # The message must cite the requested model name
    assert f"'{target_model}'" in rag_err.message
    # Must NOT contain the generic .env fallback message
    assert "Please check LLM_MODEL in your backend .env file" not in rag_err.message


@pytest.mark.anyio
async def test_sqlite_schema_migration_idempotent():
    """Verify _migrate_sqlite_schema safely adds missing columns and is completely idempotent."""
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    async with test_engine.begin() as conn:
        # Create a mock legacy research_tasks table without model and temperature
        await conn.execute(text("""
            CREATE TABLE research_tasks (
                id VARCHAR(64) PRIMARY KEY,
                user_id VARCHAR(64) NOT NULL,
                question TEXT NOT NULL
            )
        """))

        # First migration run: adds missing columns
        await _migrate_sqlite_schema(conn)

        # Inspect columns
        res = await conn.execute(text("PRAGMA table_info(research_tasks)"))
        columns = {row[1] for row in res.fetchall()}
        assert "model" in columns
        assert "temperature" in columns

        # Verify user_version was updated
        v_res = await conn.execute(text("PRAGMA user_version"))
        assert v_res.scalar() == 2

        # Insert a sample row to ensure data is preserved
        await conn.execute(text("INSERT INTO research_tasks (id, user_id, question, model, temperature) VALUES ('t1', 'u1', 'q1', 'm1', 0.5)"))

        # Second migration run: should be a complete no-op (idempotent)
        await _migrate_sqlite_schema(conn)

        # Verify data persists intact
        row_res = await conn.execute(text("SELECT id, model, temperature FROM research_tasks WHERE id = 't1'"))
        row = row_res.fetchone()
        assert row[0] == "t1"
        assert row[1] == "m1"
        assert row[2] == 0.5

    await test_engine.dispose()

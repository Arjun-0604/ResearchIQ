import os
import io
import pytest
from uuid import uuid4
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.database.mongodb import connect_db, close_db, get_database


FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures", "pdfs")


@pytest.fixture(autouse=True)
async def setup_db_connection():
    await connect_db()
    yield
    await close_db()


@pytest.mark.anyio
async def test_stage7_frontend_backend_api_contract():
    """Stage 7: Verify complete HTTP API contract matching frontend client expectations."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # 1. Health check
        health_res = await client.get("/health")
        assert health_res.status_code == 200
        assert health_res.json()["status"] == "healthy"

        # 2. Registration
        test_email = f"qa_ui_{uuid4().hex[:8]}@example.com"
        test_password = "FrontendPassword123!"
        reg_payload = {"name": "UI Contract Tester", "email": test_email, "password": test_password}
        reg_res = await client.post("/api/auth/register", json=reg_payload)
        assert reg_res.status_code == 200
        reg_data = reg_res.json()
        assert reg_data["email"] == test_email.lower()
        user_id = reg_data["id"]

        # 3. Login
        login_res = await client.post("/api/auth/login", json={"email": test_email, "password": test_password})
        assert login_res.status_code == 200
        login_data = login_res.json()
        assert "access_token" in login_data
        token = login_data["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 4. Profile /me
        me_res = await client.get("/api/auth/me", headers=headers)
        assert me_res.status_code == 200
        assert me_res.json()["id"] == user_id

        # 5. Document stats (empty initial state)
        stats_res = await client.get("/api/documents/stats", headers=headers)
        assert stats_res.status_code == 200
        stats = stats_res.json()
        assert stats["documents"] == 0

        # 6. Upload PDF document
        pdf_path = os.path.join(FIXTURES_DIR, "sample_research.pdf")
        with open(pdf_path, "rb") as f:
            pdf_bytes = f.read()

        files = {"file": ("sample_research.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
        upload_res = await client.post("/api/documents/upload", headers=headers, files=files)
        assert upload_res.status_code == 200
        doc_data = upload_res.json()
        assert "id" in doc_data
        doc_id = doc_data["id"]

        # 7. List documents
        list_res = await client.get("/api/documents/", headers=headers)
        assert list_res.status_code == 200
        docs = list_res.json()
        assert len(docs) >= 1
        assert any(d["id"] == doc_id for d in docs)

        # 8. Start research task
        research_payload = {
            "question": "What is the architecture of ResearchIQ?",
            "document_ids": [doc_id],
            "mode": "documents"
        }
        start_res = await client.post("/api/research/", headers=headers, json=research_payload)
        assert start_res.status_code == 200
        research_data = start_res.json()
        assert "id" in research_data
        task_id = research_data["id"]

        # 9. Get research task status
        get_research_res = await client.get(f"/api/research/{task_id}", headers=headers)
        assert get_research_res.status_code == 200
        assert get_research_res.json()["id"] == task_id

        # 10. Clean up document
        del_doc_res = await client.delete(f"/api/documents/{doc_id}", headers=headers)
        assert del_doc_res.status_code == 200

        # 11. Clean up account
        del_acc_res = await client.delete("/api/auth/account", headers=headers)
        assert del_acc_res.status_code == 200

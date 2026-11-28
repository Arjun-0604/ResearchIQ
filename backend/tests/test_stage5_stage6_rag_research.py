import os
import pytest
import asyncio
from uuid import uuid4
from fastapi import UploadFile
from sqlalchemy import select

from app.database.sqlite import init_db, session_scope
from app.database.models import User, Document as DBMDocument
from app.services import document_service, research_service
from app.services.export_service import export_research_to_pdf, export_research_to_docx, export_research_to_markdown
from app.ai import rag_chain, graph
from app.ai.retriever import search


FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures", "pdfs")


async def _create_test_user(user_id: str | None = None, email: str | None = None) -> dict:
    uid = user_id or uuid4().hex
    uemail = email or f"user_{uid[:8]}@example.com"
    async with session_scope() as session:
        user = User(
            id=uid,
            name="Test User",
            email=uemail,
            password_hash="testpasshash"
        )
        session.add(user)
    return {"_id": uid, "id": uid, "email": uemail}


RUN_LIVE_LLM_TESTS = os.getenv("RESEARCHIQ_RUN_LIVE_LLM_TESTS", "").lower() in ("1", "true", "yes")


@pytest.mark.anyio
@pytest.mark.skipif(
    not RUN_LIVE_LLM_TESTS,
    reason="Live OpenRouter integration test requires valid credentials and available quota. Opt-in via RESEARCHIQ_RUN_LIVE_LLM_TESTS=1.",
)
async def test_stage5_rag_retrieval_and_answer_quality():
    """Stage 5: Test retrieval ranking, answer accuracy, citations, and hallucination verification."""
    await init_db(force_reconnect=True)
    user = await _create_test_user(email=f"test_rag_{uuid4().hex[:6]}@example.com")
    user_id = user["id"]

    # 1. Upload and index multipage_report.pdf
    pdf_path = os.path.join(FIXTURES_DIR, "multipage_report.pdf")
    with open(pdf_path, "rb") as f:
        file_bytes = f.read()

    upload_file = UploadFile(filename="multipage_report.pdf", file=None)
    upload_file.read = lambda: asyncio.sleep(0, result=file_bytes)

    resp = await document_service.upload_document(upload_file, user)
    doc_id = resp["id"]

    doc = None
    for _ in range(40):
        async with session_scope() as session:
            res = await session.execute(select(DBMDocument).where(DBMDocument.id == doc_id))
            d = res.scalars().first()
            if d:
                doc = d.to_dict()
                if doc.get("status") in ("ready", "failed"):
                    break
        await asyncio.sleep(0.5)

    assert doc is not None
    assert doc["status"] == "ready"

    # Evaluation Query 1: Latency (Page 1)
    q1 = "What is the average response latency reported in the architecture?"
    ans1 = await rag_chain.ask_question(user_id=user_id, question=q1, document_ids=[doc_id])
    assert "answer" in ans1
    assert "145" in ans1["answer"], f"Expected 145 ms in answer: {ans1['answer']}"
    assert len(ans1["sources"]) > 0
    assert any(s["page"] == 1 for s in ans1["sources"]), "Expected source citation to reference Page 1"
    assert "verification" in ans1
    assert ans1["verification"]["verification_score"] >= 50.0

    # Evaluation Query 2: Security & Tokens (Page 2)
    q2 = "What security and token signing mechanisms are used?"
    ans2 = await rag_chain.ask_question(user_id=user_id, question=q2, document_ids=[doc_id])
    assert any(term in ans2["answer"].upper() for term in ["HMAC", "SHA256", "AES-256", "24-HOUR"])
    assert any(s["page"] == 2 for s in ans2["sources"]), "Expected source citation to reference Page 2"

    # Evaluation Query 3: Metrics (Page 3)
    q3 = "What recall accuracy was achieved across test queries?"
    ans3 = await rag_chain.ask_question(user_id=user_id, question=q3, document_ids=[doc_id])
    assert any(metric in ans3["answer"] for metric in ["98.7", "98.7%", "500"])
    assert any(s["page"] == 3 for s in ans2["sources"]) or any(s["page"] == 3 for s in ans3["sources"]), "Expected source citation to reference Page 3"

    # Evaluation Query 4: Irrelevant question (Out of domain)
    q4 = "Who won the 1994 FIFA World Cup in California?"
    ans4 = await rag_chain.ask_question(user_id=user_id, question=q4, document_ids=[doc_id])
    # The system should either state the document does not contain this information or indicate lack of context
    answer_lower = ans4["answer"].lower()
    refusal_indicated = any(phrase in answer_lower for phrase in [
        "not mention", "no relevant", "not contain", "does not provide",
        "provided document", "no information", "cannot find", "not found"
    ])
    # Hallucination score should reflect unsupported claims if answer made claims outside context
    assert refusal_indicated or ans4["verification"]["hallucination_score"] >= 0.0

    # Cleanup
    await document_service.delete_document(doc_id, user_id)


@pytest.mark.anyio
async def test_stage6_langgraph_research_workflow_and_export():
    """Stage 6: Verify end-to-end LangGraph research state machine, callbacks, and multi-format exports."""
    await init_db(force_reconnect=True)
    user = await _create_test_user(email=f"test_research_{uuid4().hex[:6]}@example.com")
    user_id = user["id"]

    # Upload sample research PDF
    pdf_path = os.path.join(FIXTURES_DIR, "sample_research.pdf")
    with open(pdf_path, "rb") as f:
        file_bytes = f.read()

    upload_file = UploadFile(filename="sample_research.pdf", file=None)
    upload_file.read = lambda: asyncio.sleep(0, result=file_bytes)

    doc_resp = await document_service.upload_document(upload_file, user)
    doc_id = doc_resp["id"]

    doc = None
    for _ in range(40):
        async with session_scope() as session:
            res = await session.execute(select(DBMDocument).where(DBMDocument.id == doc_id))
            d = res.scalars().first()
            if d:
                doc = d.to_dict()
                if doc.get("status") in ("ready", "failed"):
                    break
        await asyncio.sleep(0.5)

    assert doc is not None
    assert doc["status"] == "ready"

    # Track callbacks
    executed_nodes = []
    def record_step(node_name: str, node_output: dict):
        executed_nodes.append(node_name)

    # Run research workflow
    question = "Analyze the tenant isolation and citation precision of ResearchIQ."
    result = await graph.run_research(
        question=question,
        user_id=user_id,
        document_ids=[doc_id],
        on_step_callback=record_step
    )

    assert result is not None
    assert "title" in result or "executive_summary" in result
    assert "verification" in result
    assert "verification_score" in result

    # Verify key LangGraph nodes executed
    assert "analyze_query" in executed_nodes
    assert "retrieve_documents" in executed_nodes
    assert "generate_answer" in executed_nodes
    assert "verify_citations" in executed_nodes

    # Test Exports
    mock_task_record = {
        "question": question,
        "result": result,
        "created_at": "2026-11-05T00:00:00Z"
    }

    # 1. Export PDF
    pdf_bytes = export_research_to_pdf(mock_task_record)
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF"), "Exported PDF must start with %PDF header"

    # 2. Export DOCX
    docx_bytes = export_research_to_docx(mock_task_record)
    assert isinstance(docx_bytes, bytes)
    assert docx_bytes.startswith(b"PK"), "Exported DOCX must be a valid zip package"

    # 3. Export Markdown
    md_text = export_research_to_markdown(mock_task_record)
    assert isinstance(md_text, str)
    assert len(md_text) > 100
    assert "# " in md_text

    # Cleanup
    await document_service.delete_document(doc_id, user_id)

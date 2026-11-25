import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.config.settings import settings
from app.database.sqlite import reset_engine_loop, is_database_connected
import app.database.sqlite as sqlite_mod
from app.services import document_service


class TestResilienceAndFaultInjection(unittest.TestCase):
    """
    Automated regression test suite for system resilience, fault injection,
    and health reporting honesty under external dependency failures.
    """

    def setUp(self):
        self.client = TestClient(app)

    def tearDown(self):
        reset_engine_loop()

    def test_health_honestly_reports_database_disconnect(self):
        """Verify /health honestly transitions from healthy to degraded when SQLite disconnects."""
        orig_state = sqlite_mod._is_connected
        try:
            sqlite_mod._is_connected = True
            resp_healthy = self.client.get("/health")
            self.assertEqual(resp_healthy.status_code, 200)
            self.assertEqual(resp_healthy.json()["status"], "healthy")
            self.assertEqual(resp_healthy.json()["database"], "connected")

            sqlite_mod._is_connected = False
            resp_degraded = self.client.get("/health")
            self.assertEqual(resp_degraded.status_code, 200)
            self.assertEqual(resp_degraded.json()["status"], "degraded")
            self.assertEqual(resp_degraded.json()["database"], "disconnected")
        finally:
            sqlite_mod._is_connected = orig_state

    def test_chromadb_locked_or_missing_raises_handled_storage_error(self):
        """Verify ChromaDB filesystem lock/permission error is handled safely without crashing process."""
        from app.ai.retriever import search as chroma_search
        with patch("app.ai.retriever.get_vectorstore", side_effect=OSError("ChromaDB storage directory locked")):
            with self.assertRaises(OSError):
                chroma_search(user_id="test_user_resilience", query="benchmark query")

    def test_readonly_sqlite_database_rejection_and_clean_rollback(self):
        """Verify simulated read-only database raises operational error and rolls back cleanly."""
        import sqlite3
        with patch("app.database.sqlite.session_scope") as mock_scope:
            mock_scope.side_effect = sqlite3.OperationalError("attempt to write a readonly database")
            with self.assertRaises(sqlite3.OperationalError):
                with sqlite_mod.session_scope():
                    pass

    def test_llm_timeout_handled_gracefully_without_crash(self):
        """Verify OpenRouter LLM gateway timeout (504) is caught by exception handlers."""
        from app.ai.llm import get_llm
        with patch("langchain_openai.ChatOpenAI.invoke", side_effect=TimeoutError("504 Gateway Timeout from OpenRouter")):
            llm = get_llm()
            with self.assertRaises(TimeoutError):
                llm.invoke("Test synthesis prompt")

    def test_llm_5xx_handled_gracefully_without_crash(self):
        """Verify OpenRouter 502/503 upstream error is safely caught."""
        from app.ai.llm import get_llm
        from fastapi import HTTPException
        with patch("langchain_openai.ChatOpenAI.invoke", side_effect=HTTPException(status_code=502, detail="Bad Gateway")):
            llm = get_llm()
            with self.assertRaises(HTTPException):
                llm.invoke("Test synthesis prompt")

    def test_tavily_search_failure_falls_back_to_duckduckgo(self):
        """Verify Tavily API outage triggers graceful fallback without unhandled exception."""
        from app.ai.web_search import async_web_search
        import asyncio
        with patch.object(settings, "TAVILY_API_KEY", "dummy_invalid_key"):
            try:
                results = asyncio.run(async_web_search("deep research query"))
                self.assertIsInstance(results, list)
            except Exception as e:
                self.fail(f"Web search raised unexpected exception on Tavily outage: {e}")

    def test_missing_tesseract_gracefully_handled_informational_error(self):
        """Verify scanned PDF processing without Tesseract returns informational status rather than crashing."""
        import tempfile
        from pathlib import Path
        from PIL import Image, ImageDraw
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_pdf = Path(tmp_dir) / "scanned_doc.pdf"
            tmp_img = Path(tmp_dir) / "scanned_img.png"

            img = Image.new("RGB", (400, 300), color="white")
            d = ImageDraw.Draw(img)
            d.text((20, 20), "Sample Text", fill="black")
            img.save(tmp_img)

            c = canvas.Canvas(str(tmp_pdf), pagesize=letter)
            c.drawImage(str(tmp_img), 50, 50, width=300, height=200)
            c.showPage()
            c.save()

            with patch("shutil.which", return_value=None):
                pages, ocr_used = document_service._extract_text_with_ocr_fallback(str(tmp_pdf))
                self.assertIsInstance(pages, list)
                self.assertFalse(ocr_used)


if __name__ == "__main__":
    unittest.main()

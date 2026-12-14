import unittest
import os
import sys
from unittest.mock import patch, MagicMock

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from tests.mock_env import setup_mock_modules, run_coro
setup_mock_modules()

from app.ai.rag_chain import DocumentSummaryError, summarize_document


class MockOpenAIError(Exception):
    def __init__(self, message="LLM error"):
        super().__init__(message)


class MockAuthenticationError(MockOpenAIError):
    pass


class MockRateLimitError(MockOpenAIError):
    pass


class MockNotFoundError(MockOpenAIError):
    pass


class TestSummarizeErrorHandling(unittest.TestCase):
    def test_document_summary_error_attributes(self):
        err = DocumentSummaryError("Test error", status_code=401)
        self.assertEqual(err.message, "Test error")
        self.assertEqual(err.status_code, 401)
        self.assertEqual(str(err), "Test error")

    @patch("app.ai.rag_chain.get_vectorstore")
    def test_summarize_empty_chunks_raises_400(self, mock_get_vectorstore):
        mock_vs = MagicMock()
        mock_vs._collection.get.return_value = {"documents": []}
        mock_get_vectorstore.return_value = mock_vs

        async def _test():
            with self.assertRaises(DocumentSummaryError) as ctx:
                await summarize_document("user_123", "doc_123")
            self.assertEqual(ctx.exception.status_code, 400)
            self.assertIn("no indexed text chunks", ctx.exception.message)

        run_coro(_test())

    @patch("app.ai.rag_chain.get_llm")
    @patch("app.ai.rag_chain.get_vectorstore")
    def test_summarize_auth_error_raises_502(self, mock_get_vectorstore, mock_get_llm):
        mock_vs = MagicMock()
        mock_vs._collection.get.return_value = {"documents": ["Chunk 1 text"]}
        mock_get_vectorstore.return_value = mock_vs

        mock_llm = MagicMock()

        async def mock_ainvoke(*args, **kwargs):
            raise MockAuthenticationError("Error code: 401 - Missing Authentication header")

        mock_llm.ainvoke = mock_ainvoke
        mock_get_llm.return_value = mock_llm

        async def _test():
            with self.assertRaises(DocumentSummaryError) as ctx:
                await summarize_document("user_123", "doc_123")
            self.assertEqual(ctx.exception.status_code, 502)
            self.assertIn("OpenRouter authentication failed", ctx.exception.message)
            self.assertIn("LLM_API_KEY", ctx.exception.message)

        run_coro(_test())

    @patch("app.ai.rag_chain.get_llm")
    @patch("app.ai.rag_chain.get_vectorstore")
    def test_summarize_rate_limit_error_raises_429(self, mock_get_vectorstore, mock_get_llm):
        mock_vs = MagicMock()
        mock_vs._collection.get.return_value = {"documents": ["Chunk 1 text"]}
        mock_get_vectorstore.return_value = mock_vs

        mock_llm = MagicMock()

        async def mock_ainvoke(*args, **kwargs):
            raise MockRateLimitError("Rate limit exceeded - credits exhausted")

        mock_llm.ainvoke = mock_ainvoke
        mock_get_llm.return_value = mock_llm

        async def _test():
            with self.assertRaises(DocumentSummaryError) as ctx:
                await summarize_document("user_123", "doc_123")
            self.assertEqual(ctx.exception.status_code, 429)
            self.assertIn("rate limit or credit quota exceeded", ctx.exception.message)

        run_coro(_test())

    @patch("app.ai.rag_chain.get_llm")
    @patch("app.ai.rag_chain.get_vectorstore")
    def test_summarize_model_not_found_raises_404(self, mock_get_vectorstore, mock_get_llm):
        mock_vs = MagicMock()
        mock_vs._collection.get.return_value = {"documents": ["Chunk 1 text"]}
        mock_get_vectorstore.return_value = mock_vs

        mock_llm = MagicMock()

        async def mock_ainvoke(*args, **kwargs):
            raise MockNotFoundError("Model not found")

        mock_llm.ainvoke = mock_ainvoke
        mock_get_llm.return_value = mock_llm

        async def _test():
            with self.assertRaises(DocumentSummaryError) as ctx:
                await summarize_document("user_123", "doc_123")
            self.assertEqual(ctx.exception.status_code, 404)
            self.assertIn("was not found or is unavailable", ctx.exception.message)

        run_coro(_test())

    @patch("app.routes.documents.rag_chain.summarize_document", side_effect=RuntimeError("secret_db_path=/var/lib/secret.db"))
    @patch("app.routes.documents.get_user_llm_preferences", return_value={"model": "openrouter/free", "temperature": 0.2})
    @patch("app.routes.documents.document_service.get_document", return_value={"id": "doc_123"})
    def test_summarize_route_does_not_leak_raw_exception(self, _mock_get_doc, _mock_prefs, _mock_sum):
        from fastapi import HTTPException
        from app.routes.documents import summarize

        async def _test():
            with self.assertRaises(HTTPException) as ctx:
                await summarize("a" * 32, {"id": "u1"})
            self.assertEqual(ctx.exception.status_code, 500)
            self.assertNotIn("secret_db_path", ctx.exception.detail)
            self.assertEqual(ctx.exception.detail, "Failed to generate summary. Please try again later.")

        run_coro(_test())


if __name__ == "__main__":
    unittest.main()

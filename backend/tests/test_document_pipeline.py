import unittest
import os
import sys
from unittest.mock import patch, MagicMock, AsyncMock

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from tests.mock_env import setup_mock_modules, run_coro, MockObjectId, MockHTTPException
setup_mock_modules()

from app.services.document_service import process_document


class TestDocumentPipeline(unittest.TestCase):
    @patch("app.services.document_service.get_database")
    @patch("app.services.document_service.asyncio.to_thread")
    def test_scanned_pdf_zero_text_marks_document_failed(self, mock_to_thread, mock_get_db):
        mock_db = MagicMock()
        mock_db.documents.update_one = AsyncMock()
        mock_get_db.return_value = mock_db

        # Mock loader returning pages with empty/whitespace content (like scanned image PDF)
        mock_page1 = MagicMock(page_content="   \n  ")
        mock_page2 = MagicMock(page_content="")
        mock_to_thread.return_value = ([mock_page1, mock_page2], False)

        doc_id = "507f1f77bcf86cd799439011"
        user_id = "507f1f77bcf86cd799439022"

        async def _test():
            await process_document(doc_id, "dummy_path.pdf", user_id)

            # Check that update_one was called setting status to failed and appropriate error message
            calls = mock_db.documents.update_one.call_args_list
            status_updates = [c[0][1]["$set"].get("status") for c in calls if "$set" in c[0][1]]
            self.assertIn("failed", status_updates)

            failed_call = [c for c in calls if c[0][1].get("$set", {}).get("status") == "failed"]
            self.assertTrue(len(failed_call) > 0)
            err_msg = failed_call[0][0][1]["$set"].get("error_message", "")
            self.assertIn("no extractable text", err_msg)

        run_coro(_test())


if __name__ == "__main__":
    unittest.main()

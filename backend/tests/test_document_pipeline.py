import unittest
import os
import sys
from unittest.mock import patch, MagicMock
from uuid import uuid4

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.database.sqlite import init_db, close_db, session_scope
from app.database.models import User, Document
from app.services.document_service import process_document
from sqlalchemy import select


class TestDocumentPipeline(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)

    async def asyncTearDown(self):
        await close_db()

    @patch("app.services.document_service.asyncio.to_thread")
    async def test_scanned_pdf_zero_text_marks_document_failed(self, mock_to_thread):
        user_id = uuid4().hex
        doc_id = uuid4().hex

        async with session_scope() as session:
            user = User(id=user_id, name="Test User", email="testpipeline@example.com", password_hash="hash")
            doc = Document(id=doc_id, user_id=user_id, filename="dummy.pdf", original_filename="dummy.pdf", file_size=100)
            session.add(user)
            session.add(doc)

        # Mock loader returning pages with empty/whitespace content (like scanned image PDF)
        mock_page1 = MagicMock(page_content="   \n  ")
        mock_page2 = MagicMock(page_content="")
        mock_to_thread.return_value = ([mock_page1, mock_page2], False)

        await process_document(doc_id, "dummy_path.pdf", user_id)

        # Check that document in SQLite was set to status=failed and appropriate error message
        async with session_scope() as session:
            res = await session.execute(select(Document).where(Document.id == doc_id))
            updated_doc = res.scalars().first()
            self.assertIsNotNone(updated_doc)
            self.assertEqual(updated_doc.status, "failed")
            self.assertIn("no extractable text", updated_doc.error_message)


if __name__ == "__main__":
    unittest.main()

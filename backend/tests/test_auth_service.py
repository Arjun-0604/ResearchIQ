import unittest
from unittest.mock import patch
import os
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.config.settings import settings
from app.database.sqlite import init_db, close_db, session_scope
from app.database.models import User, Document, Conversation, Message, ResearchTask
from app.services import auth_service
from sqlalchemy import select


class TestAuthServiceAccountDeletion(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.prev_upload_dir = settings.UPLOAD_DIRECTORY
        settings.UPLOAD_DIRECTORY = self.temp_dir.name

    async def asyncTearDown(self):
        settings.UPLOAD_DIRECTORY = self.prev_upload_dir
        self.temp_dir.cleanup()
        await close_db()

    @patch("app.services.auth_service.retriever.delete_user_collection")
    async def test_delete_account_success_deletes_verified_files(self, mock_delete_user_collection):
        user_id_str = uuid4().hex
        user = {"_id": user_id_str, "id": user_id_str, "email": "test@example.com"}

        # Create real physical test files in the isolated upload directory
        file1_path = Path(self.temp_dir.name) / "test_file_1.pdf"
        file2_path = Path(self.temp_dir.name) / "test_file_2.pdf"
        file1_path.write_bytes(b"%PDF-1.4 test file 1")
        file2_path.write_bytes(b"%PDF-1.4 test file 2")
        self.assertTrue(file1_path.exists())
        self.assertTrue(file2_path.exists())

        async with session_scope() as session:
            db_user = User(id=user_id_str, name="Test User", email="test@example.com", password_hash="hash")
            doc1 = Document(id=uuid4().hex, user_id=user_id_str, filename="test_file_1.pdf", original_filename="test1.pdf", file_size=100)
            doc2 = Document(id=uuid4().hex, user_id=user_id_str, filename="test_file_2.pdf", original_filename="test2.pdf", file_size=200)
            conv = Conversation(id=uuid4().hex, user_id=user_id_str, title="Test Conv")
            session.add_all([db_user, doc1, doc2, conv])
            await session.flush()
            msg = Message(id=uuid4().hex, conversation_id=conv.id, role="user", content="Hello")
            rtask = ResearchTask(id=uuid4().hex, user_id=user_id_str, question="Research?")
            session.add_all([msg, rtask])

        result = await auth_service.delete_account(user)

        self.assertEqual(result, {"message": "Account deleted successfully"})

        # Verify physical files deletion occurred
        self.assertFalse(file1_path.exists())
        self.assertFalse(file2_path.exists())

        # Verify ChromaDB collection deletion called with user ID
        mock_delete_user_collection.assert_called_once_with(user_id_str)

        # Verify database records deleted
        async with session_scope() as session:
            user_check = (await session.execute(select(User).where(User.id == user_id_str))).scalars().first()
            self.assertIsNone(user_check)

    @patch("app.services.auth_service.retriever.delete_user_collection")
    async def test_delete_account_missing_files_handled_gracefully(self, mock_delete_user_collection):
        user_id_str = uuid4().hex
        user = {"_id": user_id_str, "id": user_id_str, "email": "missing@example.com"}

        async with session_scope() as session:
            db_user = User(id=user_id_str, name="Missing File User", email="missing@example.com", password_hash="hash")
            doc = Document(id=uuid4().hex, user_id=user_id_str, filename="non_existent_file.pdf", original_filename="missing.pdf", file_size=100)
            session.add_all([db_user, doc])

        result = await auth_service.delete_account(user)
        self.assertEqual(result, {"message": "Account deleted successfully"})
        mock_delete_user_collection.assert_called_once_with(user_id_str)

        async with session_scope() as session:
            user_check = (await session.execute(select(User).where(User.id == user_id_str))).scalars().first()
            self.assertIsNone(user_check)

    @patch("app.services.auth_service.retriever.delete_user_collection")
    async def test_delete_account_rejected_traversal_path_fails_closed(self, mock_delete_user_collection):
        user_id_str = uuid4().hex
        user = {"_id": user_id_str, "id": user_id_str, "email": "traversal@example.com"}

        async with session_scope() as session:
            db_user = User(id=user_id_str, name="Traversal User", email="traversal@example.com", password_hash="hash")
            doc1 = Document(id=uuid4().hex, user_id=user_id_str, filename="../../etc/passwd", original_filename="passwd.pdf", file_size=100)
            doc2 = Document(id=uuid4().hex, user_id=user_id_str, filename="..", original_filename="dotdot.pdf", file_size=100)
            session.add_all([db_user, doc1, doc2])

        result = await auth_service.delete_account(user)
        self.assertEqual(result, {"message": "Account deleted successfully"})

        async with session_scope() as session:
            user_check = (await session.execute(select(User).where(User.id == user_id_str))).scalars().first()
            self.assertIsNone(user_check)

    def test_object_id_is_imported_and_defined(self):
        self.assertTrue(hasattr(auth_service, "validate_object_id"))


if __name__ == "__main__":
    unittest.main()

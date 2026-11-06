import unittest
from unittest.mock import patch
import os
import sys
from uuid import uuid4

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.database.sqlite import init_db, close_db, session_scope
from app.database.models import User, Document, Conversation, Message, ResearchTask
from app.services import auth_service
from sqlalchemy import select


class TestAuthServiceAccountDeletion(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)

    async def asyncTearDown(self):
        await close_db()

    @patch("app.services.auth_service.retriever.delete_user_collection")
    @patch("os.path.exists")
    @patch("os.remove")
    async def test_delete_account_success(
        self, mock_os_remove, mock_os_exists, mock_delete_user_collection
    ):
        user_id_str = uuid4().hex
        user = {"_id": user_id_str, "id": user_id_str, "email": "test@example.com"}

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

        mock_os_exists.return_value = True

        result = await auth_service.delete_account(user)

        self.assertEqual(result, {"message": "Account deleted successfully"})

        # Verify physical files deletion attempted
        self.assertEqual(mock_os_remove.call_count, 2)

        # Verify ChromaDB collection deletion called with user ID
        mock_delete_user_collection.assert_called_once_with(user_id_str)

        # Verify database records deleted
        async with session_scope() as session:
            user_check = (await session.execute(select(User).where(User.id == user_id_str))).scalars().first()
            self.assertIsNone(user_check)

    def test_object_id_is_imported_and_defined(self):
        self.assertTrue(hasattr(auth_service, "validate_object_id"))


if __name__ == "__main__":
    unittest.main()

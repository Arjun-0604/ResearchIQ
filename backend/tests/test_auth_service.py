import unittest
from unittest.mock import patch, MagicMock, AsyncMock
import os
import sys

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from tests.mock_env import setup_mock_modules, MockObjectId, run_coro
setup_mock_modules()

from app.services import auth_service


class TestAuthServiceAccountDeletion(unittest.TestCase):
    @patch("app.services.auth_service.get_database")
    @patch("app.services.auth_service.retriever.delete_user_collection")
    @patch("os.path.exists")
    @patch("os.remove")
    def test_delete_account_success(
        self, mock_os_remove, mock_os_exists, mock_delete_user_collection, mock_get_db
    ):
        mock_db = MagicMock()
        mock_get_db.return_value = mock_db

        user_id_str = "507f1f77bcf86cd799439011"
        user_oid = MockObjectId(user_id_str)
        user = {"_id": user_oid, "email": "test@example.com"}

        # Mock document list with physical files
        mock_doc_cursor = MagicMock()
        mock_doc_cursor.to_list = AsyncMock(return_value=[
            {"filename": "test_file_1.pdf"},
            {"filename": "test_file_2.pdf"}
        ])
        mock_db.documents.find.return_value = mock_doc_cursor
        mock_db.documents.delete_many = AsyncMock()

        # Mock conversations
        mock_conv_cursor = MagicMock()
        conv_oid_1 = MockObjectId("507f1f77bcf86cd799439022")
        mock_conv_cursor.to_list = AsyncMock(return_value=[
            {"_id": conv_oid_1}
        ])
        mock_db.conversations.find.return_value = mock_conv_cursor
        mock_db.conversations.delete_many = AsyncMock()
        mock_db.messages.delete_many = AsyncMock()

        # Mock research tasks and users
        mock_db.research_tasks.delete_many = AsyncMock()
        mock_db.users.delete_one = AsyncMock()

        mock_os_exists.return_value = True

        result = run_coro(auth_service.delete_account(user))

        self.assertEqual(result, {"message": "Account deleted successfully"})

        # Verify physical files deletion attempted
        self.assertEqual(mock_os_remove.call_count, 2)

        # Verify ChromaDB collection deletion called with user ID
        mock_delete_user_collection.assert_called_once_with(user_id_str)

        # Verify MongoDB delete queries
        mock_db.documents.delete_many.assert_called_once_with({"user_id": user_oid})
        mock_db.messages.delete_many.assert_called_once()
        mock_db.conversations.delete_many.assert_called_once_with({"user_id": user_oid})
        mock_db.research_tasks.delete_many.assert_called_once_with({"user_id": user_oid})
        mock_db.users.delete_one.assert_called_once_with({"_id": user_oid})

    def test_object_id_is_imported_and_defined(self):
        self.assertTrue(hasattr(auth_service, "validate_object_id"))


if __name__ == "__main__":
    unittest.main()

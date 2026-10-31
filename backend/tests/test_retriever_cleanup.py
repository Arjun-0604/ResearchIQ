import unittest
from unittest.mock import patch, MagicMock
import os
import sys

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from tests.mock_env import setup_mock_modules
setup_mock_modules()

from app.ai import retriever


class TestRetrieverCleanup(unittest.TestCase):
    @patch("app.ai.retriever.get_vectorstore")
    def test_delete_user_collection_via_delete_collection_method(self, mock_get_vectorstore):
        mock_vs = MagicMock()
        mock_vs.delete_collection = MagicMock()
        mock_get_vectorstore.return_value = mock_vs

        user_id = "507f1f77bcf86cd799439011"
        retriever.delete_user_collection(user_id)

        mock_get_vectorstore.assert_called_once_with(user_id)
        mock_vs.delete_collection.assert_called_once()

    @patch("app.ai.retriever.get_vectorstore")
    def test_delete_user_collection_fallback_to_client(self, mock_get_vectorstore):
        mock_vs = MagicMock(spec=["_client"])
        mock_vs._client = MagicMock()
        mock_get_vectorstore.return_value = mock_vs

        user_id = "507f1f77bcf86cd799439011"
        retriever.delete_user_collection(user_id)

        mock_get_vectorstore.assert_called_once_with(user_id)
        mock_vs._client.delete_collection.assert_called_once_with(f"user_{user_id}")

    @patch("app.ai.retriever.get_vectorstore")
    def test_delete_user_collection_handles_exception_gracefully(self, mock_get_vectorstore):
        mock_vs = MagicMock()
        mock_vs.delete_collection.side_effect = Exception("Collection not found in ChromaDB")
        mock_get_vectorstore.return_value = mock_vs

        user_id = "507f1f77bcf86cd799439011"
        # Should not raise exception
        try:
            retriever.delete_user_collection(user_id)
        except Exception as e:
            self.fail(f"delete_user_collection raised an exception unexpectedly: {e}")

    @patch("app.ai.retriever.get_vectorstore")
    def test_delete_document_vectors(self, mock_get_vectorstore):
        mock_vs = MagicMock()
        mock_vs._collection = MagicMock()
        mock_get_vectorstore.return_value = mock_vs

        user_id = "507f1f77bcf86cd799439011"
        doc_id = "doc123"
        retriever.delete_document_vectors(user_id, doc_id)

        mock_vs._collection.delete.assert_called_once_with(where={"document_id": doc_id})


if __name__ == "__main__":
    unittest.main()

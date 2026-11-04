import unittest
import os
import sys
from unittest.mock import patch, MagicMock, AsyncMock

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from tests.mock_env import setup_mock_modules, run_coro, MockObjectId, MockHTTPException
setup_mock_modules()

from app.services.auth_service import register_user, login_user
from app.schemas.auth import RegisterRequest, LoginRequest


class TestAuthFlow(unittest.TestCase):
    @patch("app.services.auth_service.get_database")
    def test_signup_normalizes_email(self, mock_get_db):
        mock_db = MagicMock()
        mock_db.users.find_one = AsyncMock(return_value=None)
        mock_db.users.insert_one = AsyncMock(return_value=MagicMock(inserted_id=MockObjectId("507f1f77bcf86cd799439011")))
        mock_get_db.return_value = mock_db

        req = RegisterRequest(name="  Jane Doe  ", email="Jane.Doe@Example.COM", password="Password@123")

        async def _test():
            res = await register_user(req)
            self.assertEqual(res["email"], "jane.doe@example.com")
            self.assertEqual(res["name"], "Jane Doe")
            mock_db.users.find_one.assert_called_with({"email": "jane.doe@example.com"})

        run_coro(_test())

    @patch("app.services.auth_service.get_database")
    def test_login_normalizes_email(self, mock_get_db):
        mock_db = MagicMock()
        stored_user = {
            "_id": MockObjectId("507f1f77bcf86cd799439011"),
            "email": "jane.doe@example.com",
            "name": "Jane Doe",
            "password_hash": "mock_hash"
        }
        mock_db.users.find_one = AsyncMock(return_value=stored_user)
        mock_get_db.return_value = mock_db

        req = LoginRequest(email=" JANE.DOE@example.com ", password="Password@123")

        with patch("app.services.auth_service.verify_password", return_value=True):
            with patch("app.services.auth_service.create_token", return_value="mock_jwt_token"):
                async def _test():
                    res = await login_user(req)
                    self.assertEqual(res["access_token"], "mock_jwt_token")
                    self.assertEqual(res["user"]["email"], "jane.doe@example.com")
                    mock_db.users.find_one.assert_called_with({"email": "jane.doe@example.com"})

                run_coro(_test())


if __name__ == "__main__":
    unittest.main()

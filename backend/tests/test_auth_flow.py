import unittest
import asyncio
import os
import sys

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.database.sqlite import init_db, close_db, session_scope
from app.services.auth_service import register_user, login_user
from app.schemas.auth import RegisterRequest, LoginRequest
from sqlalchemy import text


class TestAuthFlow(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)

    async def asyncTearDown(self):
        async with session_scope() as session:
            await session.execute(text("DELETE FROM users"))
        await close_db()

    async def test_signup_normalizes_email(self):
        req = RegisterRequest(name="  Jane Doe  ", email="Jane.Doe@Example.COM", password="Password@123")
        res = await register_user(req)
        self.assertEqual(res["email"], "jane.doe@example.com")
        self.assertEqual(res["name"], "Jane Doe")

    async def test_login_normalizes_email(self):
        reg_req = RegisterRequest(name="Jane Doe", email="jane.doe@example.com", password="Password@123")
        await register_user(reg_req)

        login_req = LoginRequest(email=" JANE.DOE@example.COM ", password="Password@123")
        res = await login_user(login_req)
        self.assertIn("access_token", res)
        self.assertEqual(res["user"]["email"], "jane.doe@example.com")


if __name__ == "__main__":
    unittest.main()

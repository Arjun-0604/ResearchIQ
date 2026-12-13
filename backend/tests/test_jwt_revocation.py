import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt

from app.config.settings import settings
from app.database.models import RevokedToken
from app.database.sqlite import close_db, init_db, reset_engine_loop, session_scope
from app.routes.auth import logout, me
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.auth_service import login_user, register_user
from app.utils.dependencies import get_current_user
from app.utils.security import create_token, decode_token


def _creds(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


class TestJWTRevocation(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_url = f"sqlite+aiosqlite:///{os.path.join(self._tmp_dir.name, 'revocation_test.db').replace(os.sep, '/')}"
        await init_db(custom_url=self.db_url, force_reconnect=True)

    async def asyncTearDown(self):
        await close_db()
        reset_engine_loop()
        self._tmp_dir.cleanup()

    async def test_jwt_revocation_lifecycle_and_restart_persistence(self):
        await register_user(
            RegisterRequest(name="Alice", email="alice@example.com", password="Password@123")
        )
        await register_user(
            RegisterRequest(name="Bob", email="bob@example.com", password="Password@123")
        )

        alice_login_1 = await login_user(LoginRequest(email="alice@example.com", password="Password@123"))
        alice_login_2 = await login_user(LoginRequest(email="alice@example.com", password="Password@123"))
        bob_login = await login_user(LoginRequest(email="bob@example.com", password="Password@123"))

        alice_token_1 = alice_login_1["access_token"]
        alice_token_2 = alice_login_2["access_token"]
        bob_token = bob_login["access_token"]

        # Tokens carry unique jti claims
        p1 = decode_token(alice_token_1)
        p2 = decode_token(alice_token_2)
        self.assertTrue(p1.get("jti"))
        self.assertTrue(p2.get("jti"))
        self.assertNotEqual(p1["jti"], p2["jti"])

        # 1. Valid token works before logout
        alice_user = await get_current_user(_creds(alice_token_1))
        profile = await me(alice_user)
        self.assertEqual(profile["email"], "alice@example.com")

        # 2. Logout succeeds and revokes only alice_token_1
        res = await logout(_creds(alice_token_1))
        self.assertEqual(res["message"], "Logged out")

        # 3. Same token is rejected immediately after logout
        with self.assertRaises(HTTPException) as exc_ctx:
            await get_current_user(_creds(alice_token_1))
        self.assertEqual(exc_ctx.exception.status_code, 401)
        self.assertIn("revoked", exc_ctx.exception.detail.lower())

        # 4. Token-specific & user-independent: alice_token_2 and bob_token still work
        self.assertEqual((await get_current_user(_creds(alice_token_2)))["email"], "alice@example.com")
        self.assertEqual((await get_current_user(_creds(bob_token)))["email"], "bob@example.com")

        # 5. Expired token is rejected
        expired_token = jwt.encode(
            {
                "sub": alice_user["id"],
                "jti": "expired-jti",
                "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
            },
            settings.JWT_SECRET,
            algorithm=settings.JWT_ALGORITHM,
        )
        with self.assertRaises(HTTPException) as exp_ctx:
            await get_current_user(_creds(expired_token))
        self.assertEqual(exp_ctx.exception.status_code, 401)

        # 6. Invalid token is rejected
        with self.assertRaises(HTTPException) as inv_ctx:
            await get_current_user(_creds("not.a.valid.jwt"))
        self.assertEqual(inv_ctx.exception.status_code, 401)

        # 7. Revocation survives application/DB restart
        await close_db()
        reset_engine_loop()
        await init_db(custom_url=self.db_url, force_reconnect=True)

        with self.assertRaises(HTTPException) as post_restart_ctx:
            await get_current_user(_creds(alice_token_1))
        self.assertEqual(post_restart_ctx.exception.status_code, 401)
        self.assertIn("revoked", post_restart_ctx.exception.detail.lower())

        # Other tokens still work after restart
        self.assertEqual((await get_current_user(_creds(bob_token)))["email"], "bob@example.com")

        # 8. Expired revocation records are pruned on subsequent logout, while valid ones remain
        async with session_scope() as session:
            session.add(
                RevokedToken(
                    jti="stale-expired-jti",
                    expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
                )
            )
        await logout(_creds(bob_token))

        async with session_scope() as session:
            stale = await session.get(RevokedToken, "stale-expired-jti")
            self.assertIsNone(stale)
            still_valid_revocation = await session.get(RevokedToken, p1["jti"])
            self.assertIsNotNone(still_valid_revocation)

        # 9. Concurrent logout with the same token is idempotent and safe
        import asyncio
        concurrent_results = await asyncio.gather(
            logout(_creds(alice_token_2)),
            logout(_creds(alice_token_2)),
            logout(_creds(alice_token_2)),
        )
        self.assertTrue(all(r["message"] == "Logged out" for r in concurrent_results))
        with self.assertRaises(HTTPException) as conc_ctx:
            await get_current_user(_creds(alice_token_2))
        self.assertEqual(conc_ctx.exception.status_code, 401)

        # 10. Existing login/token creation still issues fresh working tokens
        fresh_token = create_token({"sub": alice_user["id"]})
        self.assertEqual((await get_current_user(_creds(fresh_token)))["email"], "alice@example.com")

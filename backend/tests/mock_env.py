"""
Test environment setup: provides compatible mocks for third-party libraries
(bson, fastapi, pydantic, motor, etc.) when running in an uninstalled/sandboxed environment.
"""

import sys
import re
from unittest.mock import MagicMock


class MockInvalidId(ValueError):
    pass


class MockObjectId:
    _HEX_RE = re.compile(r"^[0-9a-fA-F]{24}$")

    def __init__(self, val=None):
        if val is None:
            self._str = "0123456789abcdef01234567"
        elif isinstance(val, MockObjectId):
            self._str = val._str
        elif isinstance(val, str) and self.is_valid(val):
            self._str = val.lower()
        else:
            raise MockInvalidId(f"'{val}' is not a valid ObjectId, it must be a 12-byte input or a 24-character hex string")

    @classmethod
    def is_valid(cls, val):
        if isinstance(val, (MockObjectId,)):
            return True
        if isinstance(val, str) and cls._HEX_RE.match(val):
            return True
        return False

    def __eq__(self, other):
        if isinstance(other, MockObjectId):
            return self._str == other._str
        if isinstance(other, str):
            return self._str == other.lower()
        return False

    def __str__(self):
        return self._str

    def __repr__(self):
        return f"ObjectId('{self._str}')"

    def __hash__(self):
        return hash(self._str)


try:
    from fastapi import HTTPException as _FastAPIHTTPException
    MockHTTPException = _FastAPIHTTPException
except ImportError:
    class MockHTTPException(Exception):
        def __init__(self, status_code: int, detail: str = None, headers: dict = None):
            self.status_code = status_code
            self.detail = detail
            self.headers = headers or {}
            super().__init__(f"HTTP {status_code}: {detail}")


try:
    from fastapi import status as _FastAPIStatus
    MockStatus = _FastAPIStatus
except ImportError:
    class MockStatus:
        HTTP_200_OK = 200
        HTTP_201_CREATED = 201
        HTTP_400_BAD_REQUEST = 400
        HTTP_401_UNAUTHORIZED = 401
        HTTP_403_FORBIDDEN = 403
        HTTP_404_NOT_FOUND = 404
        HTTP_500_INTERNAL_SERVER_ERROR = 500


def run_coro(coro):
    """
    Drives an async coroutine synchronously to completion without opening
    OS loopback sockets, allowing instant test execution in sandboxed environments.
    """
    while True:
        try:
            coro.send(None)
        except StopIteration as e:
            return e.value


def setup_mock_modules():
    """Ensure modules exist in sys.modules so app imports succeed in tests."""
    try:
        import bson
    except ImportError:
        if "bson" not in sys.modules:
            bson_mock = MagicMock()
            bson_mock.ObjectId = MockObjectId
            bson_mock.errors = MagicMock()
            bson_mock.errors.InvalidId = MockInvalidId
            sys.modules["bson"] = bson_mock
            sys.modules["bson.errors"] = bson_mock.errors

    try:
        import fastapi
    except ImportError:
        if "fastapi" not in sys.modules:
            fastapi_mock = MagicMock()
            fastapi_mock.HTTPException = MockHTTPException
            fastapi_mock.status = MockStatus
            fastapi_mock.FastAPI = MagicMock
            fastapi_mock.APIRouter = MagicMock
            fastapi_mock.Depends = lambda x: x
            fastapi_mock.Header = lambda *a, **kw: None
            fastapi_mock.UploadFile = MagicMock
            fastapi_mock.File = lambda *a, **kw: None
            fastapi_mock.Query = lambda *a, **kw: None
            sys.modules["fastapi"] = fastapi_mock

    try:
        import fastapi.security
    except ImportError:
        if "fastapi.security" not in sys.modules:
            sec_mock = MagicMock()
            sec_mock.HTTPBearer = MagicMock
            sec_mock.HTTPAuthorizationCredentials = MagicMock
            sys.modules["fastapi.security"] = sec_mock

    try:
        import fastapi.middleware.cors
    except ImportError:
        if "fastapi.middleware.cors" not in sys.modules:
            cors_mock = MagicMock()
            cors_mock.CORSMiddleware = MagicMock()
            sys.modules["fastapi.middleware"] = MagicMock()
            sys.modules["fastapi.middleware.cors"] = cors_mock

    try:
        import pydantic
    except ImportError:
        if "pydantic" not in sys.modules:
            pydantic_mock = MagicMock()

            class MockBaseModel:
                def __init__(self, **data):
                    for k, v in data.items():
                        setattr(self, k, v)

            pydantic_mock.BaseModel = MockBaseModel
            pydantic_mock.EmailStr = str
            pydantic_mock.Field = lambda *a, **kw: None
            sys.modules["pydantic"] = pydantic_mock

    try:
        import pydantic_settings
    except ImportError:
        if "pydantic_settings" not in sys.modules:
            pyd_settings_mock = MagicMock()

            class MockBaseSettings:
                def __init__(self, **values):
                    for k, v in self.__class__.__dict__.items():
                        if not k.startswith("_") and not callable(v) and not isinstance(v, property):
                            setattr(self, k, v)
                    for k, v in values.items():
                        setattr(self, k, v)

            pyd_settings_mock.BaseSettings = MockBaseSettings
            pyd_settings_mock.SettingsConfigDict = lambda *a, **kw: {}
            sys.modules["pydantic_settings"] = pyd_settings_mock

    try:
        import motor.motor_asyncio
    except ImportError:
        if "motor.motor_asyncio" not in sys.modules:
            motor_mock = MagicMock()
            motor_mock.AsyncIOMotorClient = MagicMock
            sys.modules["motor"] = MagicMock()
            sys.modules["motor.motor_asyncio"] = motor_mock

    try:
        import langchain_chroma
    except ImportError:
        if "langchain_chroma" not in sys.modules:
            sys.modules["langchain_chroma"] = MagicMock()

    try:
        import langchain_huggingface
    except ImportError:
        if "langchain_huggingface" not in sys.modules:
            sys.modules["langchain_huggingface"] = MagicMock()

    try:
        import langchain_openai
    except ImportError:
        if "langchain_openai" not in sys.modules:
            sys.modules["langchain_openai"] = MagicMock()

    try:
        import langchain
    except ImportError:
        if "langchain" not in sys.modules:
            sys.modules["langchain"] = MagicMock()

    try:
        import langgraph
    except ImportError:
        if "langgraph" not in sys.modules:
            sys.modules["langgraph"] = MagicMock()
            sys.modules["langgraph.graph"] = MagicMock()

    try:
        import langchain_core
    except ImportError:
        if "langchain_core" not in sys.modules:
            lc_mock = MagicMock()
            lc_mock.__path__ = []
            sys.modules["langchain_core"] = lc_mock
            sys.modules["langchain_core.documents"] = MagicMock()
            sys.modules["langchain_core.messages"] = MagicMock()
            sys.modules["langchain_core.prompts"] = MagicMock()

    try:
        import langchain_community.document_loaders
    except ImportError:
        if "langchain_community.document_loaders" not in sys.modules:
            sys.modules["langchain_community"] = MagicMock()
            sys.modules["langchain_community.document_loaders"] = MagicMock()

    try:
        import langchain_text_splitters
    except ImportError:
        if "langchain_text_splitters" not in sys.modules:
            sys.modules["langchain_text_splitters"] = MagicMock()

    try:
        import jose
    except ImportError:
        if "jose" not in sys.modules:
            jose_mock = MagicMock()
            jose_mock.jwt = MagicMock()
            jose_mock.JWTError = Exception
            sys.modules["jose"] = jose_mock

    try:
        import bcrypt
    except ImportError:
        if "bcrypt" not in sys.modules:
            sys.modules["bcrypt"] = MagicMock()

from pathlib import Path
from typing import List, Union, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator
from sqlalchemy.engine import make_url

_backend_dir = Path(__file__).resolve().parent.parent.parent
_env_path = _backend_dir / ".env"

class Settings(BaseSettings):
    BACKEND_DIR: Path = _backend_dir
    DATA_DIRECTORY: str = "./data"
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/researchiq.db"
    DATABASE_NAME: str = "research_agent"
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_HOURS: int = 24
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "openai/gpt-4o-mini"
    LLM_BASE_URL: str = "https://openrouter.ai/api/v1"
    CHROMA_PERSIST_DIRECTORY: str = "./chroma_db"
    UPLOAD_DIRECTORY: str = "./uploads"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    MAX_FILE_SIZE: int = 20 * 1024 * 1024
    TAVILY_API_KEY: str = ""
    # Phase 4: Cross-Encoder Reranker & NLI Configuration
    RERANKER_ENABLED: bool = True
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    RERANKER_CANDIDATE_MULTIPLIER: int = 3
    RERANKER_MIN_CANDIDATES: int = 20
    RERANKER_MAX_CANDIDATES: int = 50
    RETRIEVAL_MIN_SCORE: float = 0.35
    NLI_ENABLED: bool = True
    NLI_MODEL: str = "cross-encoder/nli-deberta-v3-small"
    # Security: Rate Limiting & Proxy Configuration (Audit Finding F-04)
    ENVIRONMENT: str = "production"
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_STORAGE: str = "memory"
    REDIS_URL: Optional[str] = None
    TRUST_PROXY_HEADERS: bool = False
    RATE_LIMIT_TRUSTED_PROXIES: Union[List[str], str] = "127.0.0.1,::1"
    SERVER_WORKERS: int = 1

    @property
    def trusted_proxies_list(self) -> List[str]:
        """Normalise RATE_LIMIT_TRUSTED_PROXIES to a list of strings."""
        if isinstance(self.RATE_LIMIT_TRUSTED_PROXIES, str):
            return [p.strip() for p in self.RATE_LIMIT_TRUSTED_PROXIES.split(",") if p.strip()]
        return [str(p).strip() for p in self.RATE_LIMIT_TRUSTED_PROXIES if str(p).strip()]

    # Accept a list or a comma‑separated string for CORS origins
    CORS_ORIGINS: Union[List[str], str] = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    @property
    def cors_origins_list(self) -> List[str]:
        """Normalise ``CORS_ORIGINS`` to a list of strings.
        The field may be a string (comma‑separated) or already a list.
        """
        if isinstance(self.CORS_ORIGINS, str):
            # Split on commas, strip whitespace, discard empties
            return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        # Already a list – ensure all elements are strings and non‑empty
        return [str(o).strip() for o in self.CORS_ORIGINS if str(o).strip()]

    def resolve_storage_path(self, target: Union[str, Path]) -> Path:
        """
        Resolves a filesystem target against canonical BACKEND_DIR if relative.
        If target is already absolute, returns target.resolve().
        """
        p = Path(target)
        if p.is_absolute():
            return p.resolve()
        return (self.BACKEND_DIR / p).resolve()

    @model_validator(mode="after")
    def _normalize_storage_paths(self) -> "Settings":
        """
        Ensures persistent storage locations are deterministically resolved to
        canonical absolute paths rooted at BACKEND_DIR, independent of process CWD.
        Preserves explicitly supplied absolute paths (e.g. Docker container paths).
        """
        # 1. Resolve DATA_DIRECTORY
        self.DATA_DIRECTORY = str(self.resolve_storage_path(self.DATA_DIRECTORY))

        # 2. Resolve UPLOAD_DIRECTORY
        self.UPLOAD_DIRECTORY = str(self.resolve_storage_path(self.UPLOAD_DIRECTORY))

        # 3. Resolve CHROMA_PERSIST_DIRECTORY
        self.CHROMA_PERSIST_DIRECTORY = str(self.resolve_storage_path(self.CHROMA_PERSIST_DIRECTORY))

        # 4. Resolve DATABASE_URL if relative SQLite URL
        if self.DATABASE_URL and ":memory:" not in self.DATABASE_URL:
            prefix = "sqlite+aiosqlite:///"
            if self.DATABASE_URL.startswith(prefix):
                parsed = make_url(self.DATABASE_URL)
                if parsed.database and parsed.database != ":memory:":
                    db_p = Path(parsed.database)
                    if not db_p.is_absolute():
                        abs_db = (self.BACKEND_DIR / db_p).resolve()
                        self.DATABASE_URL = f"sqlite+aiosqlite:///{abs_db.as_posix()}"
        return self

    @model_validator(mode="after")
    def _validate_jwt_secret(self) -> "Settings":
        """
        Hardens JWT_SECRET enforcement unconditionally across all environments.
        Rejects missing, empty, whitespace-only, short (<32 chars), and known
        example / documentation placeholder strings.
        """
        raw_secret = self.JWT_SECRET
        secret = (raw_secret or "").strip()

        if not secret:
            raise ValueError(
                "CRITICAL SECURITY CONFIGURATION ERROR: JWT_SECRET is missing or empty. "
                "Configure a secure 256-bit key in your environment or .env file."
            )

        disallowed_placeholders = {
            "change_this_secret",
            "change_this_secret_key",
            "your_32_byte_random_hex_jwt_secret_key_here",
            "your_64_character_hex_secret_key_here",
            "your_generated_secure_jwt_secret_hex_key",
            "your_secret_key",
            "your-secret-key",
            "your-jwt-secret",
            "your_jwt_secret",
            "your_secret_key_here",
            "changeme",
            "secret",
            "change_me",
            "replace_with_your_secret",
            "replace_this_secret",
            "your_api_key_here",
            "your-secret-key-here",
            "your_jwt_secret_here",
            "change_me_to_a_secure_random_key",
            "change_this_to_a_secure_random_key",
        }

        if secret.lower() in disallowed_placeholders:
            raise ValueError(
                "CRITICAL SECURITY CONFIGURATION ERROR: JWT_SECRET matches a known insecure default or documentation placeholder. "
                "Generate a cryptographically secure key using: python -c \"import secrets; print(secrets.token_hex(32))\""
            )

        if len(secret) < 32:
            raise ValueError(
                f"CRITICAL SECURITY CONFIGURATION ERROR: JWT_SECRET is too short ({len(secret)} characters). "
                "It must be at least 32 characters (256 bits) for HMAC-SHA256 security."
            )

        self.JWT_SECRET = secret
        return self

    model_config = SettingsConfigDict(
        env_file=(str(_env_path), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

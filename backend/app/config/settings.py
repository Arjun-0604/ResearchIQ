from pathlib import Path
from typing import List, Union, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

_env_path = Path(__file__).resolve().parent.parent.parent / ".env"

class Settings(BaseSettings):
    DATA_DIRECTORY: str = "./data"
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/researchiq.db"
    DATABASE_NAME: str = "research_agent"
    JWT_SECRET: str = "change_this_secret"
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

    model_config = SettingsConfigDict(
        env_file=(str(_env_path), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

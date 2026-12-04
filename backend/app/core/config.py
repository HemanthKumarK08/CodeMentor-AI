import os
from typing import List, Union
from pydantic import AnyHttpUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    PROJECT_NAME: str = "CodeMentor AI"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    LOG_JSON_FORMAT: bool = False

    # Database
    DATABASE_URL: str = "mysql+pymysql://root:password@localhost:3306/codementor_ai"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE: int = 3600
    DB_POOL_PRE_PING: bool = True

    # Security & JWT Tokens
    # Argon2id / bcrypt hashing; JWT signing
    JWT_SECRET: str = "dev_secret_codementor_ai_super_secure_jwt_key_2026_mca_project_key_min32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15  # Short-lived access token
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7     # Refresh token lifetime

    # Cookies configuration (Development vs Production)
    COOKIE_SECURE: bool = False             # Set to True when served over HTTPS in production
    COOKIE_SAMESITE: str = "lax"            # "lax" for development; "none" if cross-site HTTPS
    REFRESH_COOKIE_NAME: str = "codementor_refresh_token"

    # Distributed Rate Limiting & Proxy Trust
    RATELIMIT_STORAGE_URI: str = "memory://"  # "memory://" for single process; "redis://host:6379/0" for multi-worker
    TRUSTED_PROXIES: List[str] = ["127.0.0.1", "::1"]

    # CORS
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    # Generative AI Configurable Models (Non-hardcoded)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"
    GEMINI_FALLBACK_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_TEMPERATURE: float = 0.2
    GEMINI_MAX_OUTPUT_TOKENS: int = 4096
    GEMINI_TIMEOUT_SECONDS: float = 45.0

    # Phase 4 RAG Retrieval & Context Limits
    RAG_TOP_K: int = 10
    RAG_MAX_CONTEXT_TOKENS: int = 6000
    RAG_MAX_CONTEXT_CHARS: int = 24000
    RAG_MAX_CHARS_PER_CHUNK: int = 2500
    RAG_MIN_SIMILARITY_SCORE: float = 0.10

    # Storage paths
    STORAGE_PROJECTS_DIR: str = os.path.abspath(
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "storage", "projects")
    )
    CHROMA_PERSIST_DIR: str = os.path.abspath(
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "storage", "chroma", "persistent")
    )
    VECTOR_DB_DIR: str = os.path.abspath(
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "vector_db")
    )

    # Phase 3 Code Intelligence & Indexing Config
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_BATCH_SIZE: int = 32
    TARGET_CHUNK_LINES: int = 100
    MAX_CHUNK_LINES: int = 200
    OVERLAP_LINES: int = 15

    @model_validator(mode="after")
    def validate_production_environment(self) -> "Settings":
        """Enforce strict security, secrets, and configuration invariants in production."""
        if self.ENVIRONMENT.lower() == "production":
            dev_default = "dev_secret_codementor_ai_super_secure_jwt_key_2026_mca_project_key_min32chars"
            if self.JWT_SECRET == dev_default or len(self.JWT_SECRET) < 32:
                raise ValueError(
                    "Production security violation: JWT_SECRET must be set to a secure, unique key with at least 32 characters in production."
                )
            if not self.COOKIE_SECURE:
                raise ValueError(
                    "Production security violation: COOKIE_SECURE must be set to True when ENVIRONMENT is production."
                )
            if not self.GEMINI_API_KEY or not self.GEMINI_API_KEY.strip():
                raise ValueError(
                    "Production reliability violation: GEMINI_API_KEY must be provided in production."
                )
        return self


settings = Settings()

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or root .env."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "TalentMatch AI"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    MAX_UPLOAD_MB: int = Field(default=20, ge=1, le=50)

    # Database: Neon PostgreSQL recommended. Normalizes postgres:// / postgresql:// to psycopg3 driver.
    DATABASE_URL: str = "sqlite:///./talentmatch_dev.db"

    # AI provider settings (provider-independent)
    AI_MODE: str = "mock"  # "mock" | "live"
    AI_PROVIDER: str = "custom_http"  # "custom_http" | "gemini" | "openai_compatible" | "anthropic"
    AI_MODEL: str = "unconfigured-model"
    AI_API_ENDPOINT: str = ""
    AI_API_KEY: str = ""
    AI_TIMEOUT_SECONDS: int = Field(default=45, ge=5, le=180)
    AI_MAX_RETRIES: int = Field(default=2, ge=0, le=5)

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        v = value.strip()
        if v.startswith("postgres://"):
            return "postgresql+psycopg://" + v[len("postgres://"):]
        if v.startswith("postgresql://") and "+psycopg" not in v and "+asyncpg" not in v:
            return "postgresql+psycopg://" + v[len("postgresql://"):]
        return v

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def has_api_key(self) -> bool:
        key = (self.AI_API_KEY or "").strip()
        return bool(key) and key != "your_company_api_key_here"


@lru_cache
def get_settings() -> Settings:
    return Settings()

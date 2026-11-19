"""Runtime configuration. User categories live in SQLite, never in environment variables."""
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    gemini_api_key: str = Field(default="", repr=False)
    gemini_model: str = "gemini-3.5-flash-lite"
    max_upload_bytes: int = Field(default=5 * 1024 * 1024, ge=1, le=20 * 1024 * 1024)
    gemini_timeout_ms: int = Field(default=30_000, ge=1000, le=120_000)
    sqlite_path: str = "paylense.db"
    reporting_currency: str = "EGP"


@lru_cache
def get_settings() -> Settings:
    return Settings()

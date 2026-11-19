"""Validated runtime configuration; secrets and the category catalog stay server-side."""
from functools import lru_cache
import json
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    gemini_api_key: str = Field(default="", repr=False)
    gemini_model: str = "gemini-3.5-flash-lite"
    max_upload_bytes: int = Field(default=5 * 1024 * 1024, ge=1, le=20 * 1024 * 1024)
    gemini_timeout_ms: int = Field(default=30_000, ge=1000, le=120_000)
    service_api_key: str = Field(default="", repr=False)
    categories_json: str = "[]"

    def allowed_categories(self) -> list[str]:
        try:
            data = json.loads(self.categories_json)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("CATEGORIES_JSON must be a JSON array of category names") from exc
        if (
            not isinstance(data, list) or not (1 <= len(data) <= 100)
            or any(not isinstance(x, str) or not x.strip() or len(x) > 100 for x in data)
            or len(set(data)) != len(data)
        ):
            raise ValueError("CATEGORIES_JSON must contain 1-100 unique, nonempty category names")
        return data


@lru_cache
def get_settings() -> Settings:
    return Settings()

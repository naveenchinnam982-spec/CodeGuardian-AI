from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "CodeGuardian AI"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"

    # AI configuration
    ai_provider: str = "gemini"
    gemini_api_key: str = Field(default="", description="Google Gemini API key")
    gemini_model: str = Field(
        default="",
        description="Optional Gemini model name; auto-selects a supported generateContent model when empty",
    )
    ai_timeout_seconds: int = Field(default=60, ge=5, le=300)

    # Database configuration
    database_url: str = Field(default="sqlite:///./codeguardian.db")

    # Request / analysis limits
    max_code_size: int = Field(default=100_000, ge=1000, le=2_000_000)
    max_upload_size_mb: int = Field(default=10, ge=1, le=50)
    max_zip_files: int = Field(default=100, ge=1, le=500)
    max_zip_extracted_mb: int = Field(default=25, ge=1, le=200)
    max_repo_files: int = Field(default=60, ge=1, le=200)
    max_repo_file_bytes: int = Field(default=200_000, ge=1000, le=1_000_000)
    rate_limit_per_minute: int = Field(default=30, ge=5, le=600)
    store_source_code_default: bool = False

    # CORS (comma-separated origins, trailing slashes stripped automatically)
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    allowed_origin_regex: str = ""

    # GitHub API
    github_api_base: str = "https://api.github.com"
    github_timeout_seconds: int = 20

    @field_validator("gemini_api_key")
    @classmethod
    def sanitize_placeholder_key(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if cleaned.lower() in {"your_gemini_api_key", "replace_me", "changeme", "none", "null"}:
            return ""
        return cleaned

    @field_validator("database_url")
    @classmethod
    def normalize_postgres_scheme(cls, v: str) -> str:
        # Render / Heroku sometimes supply legacy postgres:// URIs rejected by SQLAlchemy 2.x
        url = (v or "").strip()
        if url.startswith("postgres://"):
            return "postgresql://" + url[len("postgres://"):]
        return url

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def origins_list(self) -> List[str]:
        origins: List[str] = []
        for raw in self.allowed_origins.split(","):
            cleaned = raw.strip().rstrip("/")
            if cleaned:
                origins.append(cleaned)
        return origins

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def max_zip_extracted_bytes(self) -> int:
        return self.max_zip_extracted_mb * 1024 * 1024

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for CodeTest backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "CodeTest API"
    environment: str = "development"
    debug: bool = False

    # PostgreSQL
    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/kodetest"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Firebase Admin
    firebase_service_account_path: str = "serviceAccountKey.json"
    firebase_service_account: str = ""

    # Judge0
    judge0_api_url: str = "https://ce.judge0.com"
    judge0_api_key: str = ""
    judge0_api_host: str = ""
    judge0_python_language_id: int = 71
    judge0_poll_interval_seconds: float = 0.5
    judge0_max_poll_seconds: float = 20.0

    # Session Cooldown
    cooldown_seconds: int = 600  # 10 minutes

    # Teacher Registration (optional invite code; if set, required on /auth/teacher/register)
    teacher_invite_code: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

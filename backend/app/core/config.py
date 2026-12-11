"""Application configuration for Project APEX backend."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings loaded from environment variables."""

    app_name: str = "Project APEX Backend"
    app_version: str = "0.1.0-phase1"
    env: str = os.getenv("APEX_ENV", "development")
    host: str = os.getenv("APEX_HOST", "0.0.0.0")
    port: int = int(os.getenv("APEX_PORT", "8000"))

    api_token: str = os.getenv("APEX_API_TOKEN", "apex-dev-token-change-in-prod")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    db_path: str = os.getenv("APEX_DB_PATH", "./data/apex.db")

    rate_limit_requests: int = int(os.getenv("APEX_RATE_LIMIT_REQUESTS", "120"))
    rate_limit_window_seconds: int = int(os.getenv("APEX_RATE_LIMIT_WINDOW_SECONDS", "60"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()

"""Centralized application configuration. The only module that reads the environment."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "CodeScope"
APP_VERSION = "0.4.0"


class Settings(BaseSettings):
    """Settings loaded from CODESCOPE_* environment variables or a local .env file."""

    model_config = SettingsConfigDict(
        env_prefix="CODESCOPE_",
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    database_url: str = "sqlite:///./data/codescope.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Where uploaded archives are extracted (read-only snapshots; never executed).
    workspace_dir: str = "./data/workspaces"
    # Comma-separated absolute directories that local-path repositories must live under.
    # Empty = any path in development, and local paths are refused in other environments.
    local_roots: str = ""
    max_upload_mb: int = 100

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def local_root_list(self) -> list[str]:
        return [r.strip() for r in self.local_roots.split(",") if r.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()

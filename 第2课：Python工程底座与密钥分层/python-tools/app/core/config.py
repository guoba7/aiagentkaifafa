"""Application settings loaded from environment-specific .env files."""

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_CONFIG_DIR = Path(__file__).resolve().parent.parent.parent / "config"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=None,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "dev"
    app_name: str = "python-tools"
    debug: bool = False
    log_level: str = "INFO"
    log_to_file: bool = False
    log_file: str = "logs/app.log"
    host: str = "0.0.0.0"
    port: int = 8000


@lru_cache
def get_settings() -> Settings:
    app_env = os.getenv("APP_ENV", "dev")
    env_file = _CONFIG_DIR / f".env.{app_env}"
    return Settings(_env_file=env_file if env_file.exists() else None)

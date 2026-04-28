"""Application settings loaded from environment / .env."""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    anthropic_api_key: str = ""

    db_path: Path = Path("data/sim.db")
    data_dir: Path = Path("data")

    default_run_budget_usd: float = 5.0

    max_concurrent_haiku: int = 20
    max_concurrent_sonnet: int = 5

    llm_timeout_seconds: int = 60
    llm_max_retries: int = 3

    use_real_llm: bool = False


settings = Settings()

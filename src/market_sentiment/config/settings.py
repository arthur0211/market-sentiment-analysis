"""Application settings using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # OpenAI / LLM
    openai_api_key: str = Field(default="", description="OpenAI API key")
    llm_model: str = Field(default="gpt-4o-mini", description="LLM model to use")
    llm_temperature: float = Field(default=0.0, description="LLM temperature")
    llm_max_tokens: int = Field(default=4096, description="Max tokens per request")

    # SEC EDGAR Compliance
    sec_user_agent: str = Field(
        default="MarketSentimentAnalysis/1.0 (contact@example.com)",
        description="User-Agent for SEC requests (must include email)",
    )

    # Database
    database_path: Path = Field(
        default=Path("data/market_sentiment.duckdb"),
        description="Path to DuckDB database",
    )

    # Pipeline
    pipeline_interval_minutes: int = Field(
        default=60, description="Pipeline execution interval in minutes"
    )
    max_retries_per_source: int = Field(
        default=3, description="Max retries per source on failure"
    )

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO", description="Logging level"
    )
    log_format: Literal["json", "console"] = Field(
        default="json", description="Log output format"
    )

    # Optional: Local LLM
    local_llm_endpoint: str | None = Field(
        default=None, description="Local LLM endpoint URL"
    )
    use_local_llm: bool = Field(default=False, description="Use local LLM instead of OpenAI")

    # Reddit (optional)
    reddit_client_id: str | None = Field(default=None)
    reddit_client_secret: str | None = Field(default=None)
    reddit_user_agent: str | None = Field(default=None)

    @property
    def data_dir(self) -> Path:
        """Get the data directory path."""
        return self.database_path.parent

    def ensure_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "snapshots").mkdir(exist_ok=True)
        (self.data_dir / "raw").mkdir(exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()



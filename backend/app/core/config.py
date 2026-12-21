"""
Centralized configuration for SolveMate AI.

Loads and validates settings from the root .env file using Pydantic Settings.
"""

from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    # General app settings
    app_name: str = "SolveMate AI"
    app_env: str = "development"
    log_level: str = "INFO"

    # Local Ollama settings
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:4b"
    ollama_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    ollama_num_ctx: int = Field(default=4096, ge=512, le=32768)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so .env is read only once."""
    return Settings()


if __name__ == "__main__":
    current_settings = get_settings()
    print("--- SolveMate AI Loaded Configuration ---")
    for key, value in current_settings.model_dump().items():
        print(f"{key}: {value}")
    print("-----------------------------------------")
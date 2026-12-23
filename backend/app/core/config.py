from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ANIMA"
    app_environment: str = "development"
    log_level: str = "INFO"

    database_url: str = (
        "postgresql+psycopg://anima:change-me-local-only"
        "@localhost:5432/anima"
    )
    stream_poll_interval_seconds: float = 1.0
    anima_operator_token: str = ""


settings = Settings()
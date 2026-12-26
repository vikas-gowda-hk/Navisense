"""All settings come from environment variables (or the .env file in the repo root)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from app import ROOT


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    environment: str = "development"
    database_url: str = "postgresql://navisense:navisense@localhost:5433/navisense"
    secret_key: str = "change-me-in-production-please-32-chars"
    access_token_minutes: int = 720
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_url: str = "http://localhost:5173"

    # Shows one-click demo logins and lets the simulator run.
    demo_mode: bool = True

    # Weather: "open-meteo" needs no key (non-commercial use). "sample" never calls the internet.
    weather_provider: str = "open-meteo"
    weather_api_url: str = "https://api.open-meteo.com/v1/forecast"

    # Email. When smtp_host is empty nothing is sent and the app says so.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "Navisense <no-reply@navisense.local>"

    # Optional: any OpenAI-compatible chat endpoint, used only to reword trip summaries.
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""

    gps_retention_hours: int = 24
    max_upload_mb: int = 5
    simulation_idle_minutes: int = 20

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url.replace("postgres://", "postgresql://", 1)
        return url.replace("postgresql://", "postgresql+psycopg://", 1)

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.is_production and settings.secret_key.startswith("change-me"):
        raise RuntimeError("Set SECRET_KEY before running in production.")
    return settings

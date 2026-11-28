from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    # Supabase Postgres (use the pooler connection string), or any SQLAlchemy URL.
    database_url: str = "postgresql+psycopg2://carebridge:carebridge@localhost:5432/carebridge"
    jwt_secret: str = "change-me-in-production"
    jwt_expire_minutes: int = 480
    cors_origins: str = "http://localhost:5173"
    cors_origin_regex: str = r"https://.*\.vercel\.app"
    reminder_service_url: str = "http://localhost:8081"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    rate_limit_per_min: int = 600
    avg_readmission_cost: float = 15200.0
    cost_per_bed_day: float = 2500.0
    public_app_url: str = "http://localhost:5173"
    auto_seed: bool = False
    seed_patients: int = 2000

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

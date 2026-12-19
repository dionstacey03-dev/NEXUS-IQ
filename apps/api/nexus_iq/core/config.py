from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False)

    app_name: str = "NEXUS IQ API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    frontend_origins: str = "http://localhost:5173"
    database_url: str | None = None
    migration_database_url: str | None = None
    auth_jwks_url: str | None = None
    auth_issuer: str | None = None
    auth_audience: str | None = None
    resend_api_key: str | None = None
    email_from: str | None = None
    email_reply_to: str | None = None
    frontend_url: str | None = None
    log_level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")

    @property
    def email_delivery_enabled(self) -> bool:
        return bool(self.resend_api_key and self.email_from and self.frontend_url)

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]

    @property
    def sqlalchemy_database_url(self) -> str | None:
        return self._normalize_database_url(self.database_url)

    @property
    def sqlalchemy_migration_url(self) -> str | None:
        return self._normalize_database_url(self.migration_database_url)

    def require_sqlalchemy_migration_url(self) -> str:
        """Return the dedicated Alembic URL or fail instead of using alembic.ini's fallback."""
        url = self.sqlalchemy_migration_url
        if not url:
            raise RuntimeError("MIGRATION_DATABASE_URL is required to run database migrations")
        return url

    @staticmethod
    def _normalize_database_url(url: str | None) -> str | None:
        if not url:
            return None
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()

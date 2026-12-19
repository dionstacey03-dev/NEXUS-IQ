import pytest

from nexus_iq.core.config import Settings


def test_cors_origins_are_trimmed() -> None:
    settings = Settings(frontend_origins="http://localhost:5173, https://example.com ")
    assert settings.cors_origins == ["http://localhost:5173", "https://example.com"]


def test_postgres_url_uses_psycopg_driver() -> None:
    settings = Settings(database_url="postgresql://user:pass@host/db")
    assert settings.sqlalchemy_database_url == "postgresql+psycopg://user:pass@host/db"


def test_migration_url_is_separate_from_runtime_url() -> None:
    settings = Settings(
        database_url="postgresql://runtime:secret@host/db",
        migration_database_url="postgresql://owner:secret@host/db",
    )
    assert settings.sqlalchemy_database_url.startswith("postgresql+psycopg://runtime:")
    assert settings.sqlalchemy_migration_url.startswith("postgresql+psycopg://owner:")


def test_migration_url_is_not_inherited_from_runtime_url() -> None:
    settings = Settings(database_url="postgresql://runtime:secret@host/db")
    assert settings.sqlalchemy_database_url.startswith("postgresql+psycopg://runtime:")
    assert settings.sqlalchemy_migration_url is None


def test_missing_migration_url_fails_closed() -> None:
    settings = Settings(database_url="postgresql://runtime:secret@host/db")
    with pytest.raises(RuntimeError, match="MIGRATION_DATABASE_URL is required"):
        settings.require_sqlalchemy_migration_url()


def test_email_delivery_requires_api_key_sender_and_frontend_url() -> None:
    assert not Settings(
        resend_api_key="re_test",
        email_from="NEXUS IQ <team@example.com>",
    ).email_delivery_enabled
    assert Settings(
        resend_api_key="re_test",
        email_from="NEXUS IQ <team@example.com>",
        frontend_url="https://app.example.com",
    ).email_delivery_enabled
    assert not Settings(
        email_from="NEXUS IQ <team@example.com>",
        frontend_url="https://app.example.com",
    ).email_delivery_enabled

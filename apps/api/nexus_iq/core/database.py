from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from nexus_iq.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    database_url = get_settings().sqlalchemy_database_url
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")
    return create_engine(database_url, pool_pre_ping=True, pool_recycle=300, connect_args={"sslmode": "require"})


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db_session() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def set_tenant_context(session: Session, *, user_id: str, organization_id: str | None = None) -> None:
    """Set transaction-local identity used by PostgreSQL RLS policies."""
    session.execute(text("SELECT set_config('app.current_user_id', :user_id, true)"), {"user_id": user_id})
    if organization_id is not None:
        session.execute(text("SELECT set_config('app.current_org_id', :organization_id, true)"), {"organization_id": organization_id})


def set_invitation_email_context(session: Session, *, email: str) -> None:
    """Set the verified invitee email for invitation-row RLS checks."""
    session.execute(
        text("SELECT set_config('app.current_user_email', :email, true)"),
        {"email": email},
    )

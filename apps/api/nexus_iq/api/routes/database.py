from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from nexus_iq.core.database import get_engine

router = APIRouter(tags=["system"])


@router.get("/health/database", summary="Database connectivity")
def database_health() -> dict[str, str]:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(status_code=503, detail="Database unavailable") from None

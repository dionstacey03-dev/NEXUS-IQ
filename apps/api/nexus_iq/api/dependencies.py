from fastapi import Depends
from sqlalchemy.orm import Session

from nexus_iq.core.database import get_db_session, set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user


def get_tenant_session(
    session: Session = Depends(get_db_session),
    user: CurrentUser = Depends(get_current_user),
) -> Session:
    set_tenant_context(session, user_id=str(user.id))
    return session

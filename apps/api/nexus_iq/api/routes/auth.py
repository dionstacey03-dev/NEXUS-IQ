from fastapi import APIRouter, Depends

from nexus_iq.core.security import CurrentUser, get_current_user

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.get("/me", summary="Current authenticated user")
def read_current_user(user: CurrentUser = Depends(get_current_user)) -> dict[str, str | None]:
    return {"id": str(user.id), "email": user.email, "name": user.name}

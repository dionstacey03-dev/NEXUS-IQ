from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient, PyJWKClientError, PyJWTError
from jwt.exceptions import PyJWKClientConnectionError
from pydantic import BaseModel

from nexus_iq.core.config import get_settings

bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser(BaseModel):
    id: UUID
    email: str | None = None
    name: str | None = None
    email_verified: bool = False


@lru_cache
def get_jwks_client() -> PyJWKClient:
    url = get_settings().auth_jwks_url
    if not url:
        raise RuntimeError("AUTH_JWKS_URL is not configured")
    return PyJWKClient(url, cache_keys=True, lifespan=300, timeout=5)


def verify_access_token(token: str) -> CurrentUser:
    settings = get_settings()
    if not settings.auth_jwks_url:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication is not configured")
    if settings.app_env.lower() == "production" and (not settings.auth_issuer or not settings.auth_audience):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Production authentication issuer and audience must be configured",
        )
    try:
        signing_key = get_jwks_client().get_signing_key_from_jwt(token)
        options = {"require": ["exp", "sub"], "verify_aud": bool(settings.auth_audience)}
        decode_args = {"algorithms": ["EdDSA"], "options": options}
        claims = jwt.decode(
            token,
            signing_key.key,
            issuer=settings.auth_issuer,
            audience=settings.auth_audience,
            **decode_args,
        )
        user_id = UUID(claims["sub"])
        return CurrentUser(
            id=user_id,
            email=claims.get("email"),
            name=claims.get("name"),
            email_verified=claims.get("emailVerified") is True,
        )
    except PyJWKClientConnectionError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication key service is temporarily unavailable",
        ) from None
    except (PyJWTError, PyJWKClientError, ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_access_token(credentials.credentials)

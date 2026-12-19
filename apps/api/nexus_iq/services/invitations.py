import hashlib
import re
import secrets

from fastapi import HTTPException


_EMAIL_PATTERN = re.compile(r"^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")


def normalize_invitation_email(email: str) -> str:
    normalized = email.strip().casefold()
    if len(normalized) > 254 or not _EMAIL_PATTERN.fullmatch(normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


def hash_invitation_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_invitation_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, hash_invitation_token(token)


def require_verified_email(*, email: str | None, email_verified: bool) -> str:
    if not email_verified or not email:
        raise HTTPException(
            status_code=403,
            detail="Verify your Neon Auth email address before accepting a workspace invitation.",
        )
    try:
        return normalize_invitation_email(email)
    except ValueError:
        raise HTTPException(status_code=403, detail="A verified email address is required.") from None

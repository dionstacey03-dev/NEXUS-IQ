import re

import pytest
from fastapi import HTTPException

from nexus_iq.services.invitations import (
    create_invitation_token,
    hash_invitation_token,
    normalize_invitation_email,
    require_verified_email,
)


def test_invitation_email_is_trimmed_and_casefolded() -> None:
    assert normalize_invitation_email("  Dion.Sellar@Example.COM  ") == "dion.sellar@example.com"


@pytest.mark.parametrize("email", ["", "not-an-email", "missing@domain", "a" * 250 + "@example.com"])
def test_invalid_invitation_email_is_rejected(email: str) -> None:
    with pytest.raises(ValueError):
        normalize_invitation_email(email)


def test_invitation_tokens_are_url_safe_and_only_hash_is_persisted() -> None:
    token, token_hash = create_invitation_token()
    assert re.fullmatch(r"[A-Za-z0-9_-]{40,}", token)
    assert token_hash == hash_invitation_token(token)
    assert token_hash != token
    assert len(token_hash) == 64


def test_invitation_acceptance_requires_verified_neon_email() -> None:
    with pytest.raises(HTTPException) as error:
        require_verified_email(email="invitee@example.com", email_verified=False)
    assert error.value.status_code == 403


def test_verified_invitation_email_is_normalized() -> None:
    assert require_verified_email(email=" Invitee@Example.com ", email_verified=True) == "invitee@example.com"

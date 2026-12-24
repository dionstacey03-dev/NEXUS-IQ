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


def test_invitation_email_reads_workspace_name_before_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import UTC, datetime
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    from uuid import uuid4

    from nexus_iq.api.routes import invitations

    organization_id = uuid4()
    invitation_id = uuid4()
    expires_at = datetime.now(UTC)
    events: list[str] = []
    session = MagicMock()

    def execute(statement, _params=None):
        sql = str(statement)
        if "SELECT name FROM organizations" in sql:
            events.append("workspace_name")
            result = MagicMock()
            result.scalar_one_or_none.return_value = "Northstar Studio"
            return result
        if "INSERT INTO workspace_invitations" in sql:
            result = MagicMock()
            result.mappings.return_value.one.return_value = {
                "id": invitation_id,
                "invited_email": "invitee@example.com",
                "role": "member",
                "expires_at": expires_at,
            }
            return result
        return MagicMock()

    session.execute.side_effect = execute
    session.commit.side_effect = lambda: events.append("commit")
    monkeypatch.setattr(invitations, "_member_manager", lambda *_args: "owner")
    monkeypatch.setattr(invitations, "_workspace_capacity", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        invitations,
        "get_settings",
        lambda: SimpleNamespace(
            email_delivery_enabled=True,
            frontend_url="https://nexus.example",
            cors_origins=["https://fallback.example"],
            resend_api_key="test-key",
            email_from="noreply@example.com",
            email_reply_to=None,
        ),
    )
    monkeypatch.setattr(
        invitations,
        "create_invitation_token",
        lambda: ("secure-token", "hashed-token"),
    )
    send_email = MagicMock()
    monkeypatch.setattr(invitations, "send_workspace_invitation", send_email)

    result = invitations.create_workspace_invitation(
        organization_id,
        invitations.WorkspaceInvitationCreate(email="invitee@example.com"),
        user=SimpleNamespace(
            id=uuid4(),
            email="owner@example.com",
            email_verified=True,
        ),
        session=session,
    )

    assert events.index("workspace_name") < events.index("commit")
    assert send_email.call_args.kwargs["organization_name"] == "Northstar Studio"
    assert result["delivery"] == "sent"

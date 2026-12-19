from uuid import uuid4

from fastapi.testclient import TestClient

from nexus_iq.main import create_app


def test_team_management_routes_require_authentication() -> None:
    client = TestClient(create_app())
    organization_id = uuid4()
    member_id = uuid4()
    requests = [
        ("get", f"/api/v1/organizations/{organization_id}/members", None),
        ("post", f"/api/v1/organizations/{organization_id}/members", {"user_id": str(uuid4()), "role": "member"}),
        ("patch", f"/api/v1/organizations/{organization_id}/members/{member_id}", {"role": "analyst"}),
        ("delete", f"/api/v1/organizations/{organization_id}/members/{member_id}", None),
    ]
    for method, path, payload in requests:
        response = getattr(client, method)(path, json=payload) if payload is not None else getattr(client, method)(path)
        assert response.status_code == 401


def test_member_role_schemas_reject_owner_assignment_and_extra_fields() -> None:
    import pytest
    from pydantic import ValidationError

    from nexus_iq.api.routes.organizations import WorkspaceMemberUpdate
    from nexus_iq.api.routes.invitations import WorkspaceInvitationCreate

    with pytest.raises(ValidationError):
        WorkspaceInvitationCreate(email="teammate@example.com", role="owner")
    with pytest.raises(ValidationError):
        WorkspaceMemberUpdate(role="owner")


def test_workspace_routes_reject_malformed_organization_uuid() -> None:
    from nexus_iq.api.dependencies import get_tenant_session
    from nexus_iq.core.security import CurrentUser, get_current_user

    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(id=uuid4())
    app.dependency_overrides[get_tenant_session] = lambda: None
    response = TestClient(app).get("/api/v1/organizations/not-a-uuid/members")
    assert response.status_code == 422


def test_workspace_member_routes_reject_malformed_member_uuid() -> None:
    from nexus_iq.api.dependencies import get_tenant_session
    from nexus_iq.core.security import CurrentUser, get_current_user

    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(id=uuid4())
    app.dependency_overrides[get_tenant_session] = lambda: None
    response = TestClient(app).delete(f"/api/v1/organizations/{uuid4()}/members/not-a-uuid")
    assert response.status_code == 422


def test_direct_user_id_membership_addition_is_disabled() -> None:
    from nexus_iq.api.dependencies import get_tenant_session
    from nexus_iq.core.security import CurrentUser, get_current_user

    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(id=uuid4())
    app.dependency_overrides[get_tenant_session] = lambda: None
    response = TestClient(app).post(
        f"/api/v1/organizations/{uuid4()}/members",
        json={"user_id": str(uuid4()), "role": "member"},
    )
    assert response.status_code == 405


def test_invitation_schema_normalizes_email_and_rejects_owner_role() -> None:
    import pytest
    from pydantic import ValidationError

    from nexus_iq.api.routes.invitations import WorkspaceInvitationCreate

    invitation = WorkspaceInvitationCreate(email="  Teammate@Example.COM  ", role="analyst")
    assert invitation.email == "teammate@example.com"
    with pytest.raises(ValidationError):
        WorkspaceInvitationCreate(email="not-an-email", role="member")
    with pytest.raises(ValidationError):
        WorkspaceInvitationCreate(email="teammate@example.com", role="owner")


def test_invitation_acceptance_rejects_unverified_email_before_database_access() -> None:
    from nexus_iq.api.dependencies import get_tenant_session
    from nexus_iq.core.security import CurrentUser, get_current_user

    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=uuid4(), email="invitee@example.com", email_verified=False
    )
    app.dependency_overrides[get_tenant_session] = lambda: None
    response = TestClient(app).post(
        f"/api/v1/organizations/invitations/{'A' * 43}/accept"
    )
    assert response.status_code == 403

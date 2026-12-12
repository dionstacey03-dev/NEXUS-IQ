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

    from nexus_iq.api.routes.organizations import WorkspaceMemberCreate, WorkspaceMemberUpdate

    with pytest.raises(ValidationError):
        WorkspaceMemberCreate(user_id=str(uuid4()), role="owner")
    with pytest.raises(ValidationError):
        WorkspaceMemberUpdate(role="owner")
    with pytest.raises(ValidationError):
        WorkspaceMemberCreate(user_id=str(uuid4()), role="member", is_owner=True)

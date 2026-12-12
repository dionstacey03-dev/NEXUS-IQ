from uuid import uuid4

from fastapi.testclient import TestClient

from nexus_iq.main import create_app


def test_leads_list_requires_authentication() -> None:
    response = TestClient(create_app()).get(f"/api/v1/organizations/{uuid4()}/leads")
    assert response.status_code == 401


def test_lead_create_requires_authentication() -> None:
    response = TestClient(create_app()).post(
        f"/api/v1/organizations/{uuid4()}/leads",
        json={"full_name": "Test Lead", "email": "lead@example.com"},
    )
    assert response.status_code == 401


def test_campaign_list_requires_authentication() -> None:
    response = TestClient(create_app()).get(f"/api/v1/organizations/{uuid4()}/campaigns")
    assert response.status_code == 401


def test_campaign_create_requires_authentication() -> None:
    response = TestClient(create_app()).post(
        f"/api/v1/organizations/{uuid4()}/campaigns",
        json={"name": "Launch", "channel": "email"},
    )
    assert response.status_code == 401

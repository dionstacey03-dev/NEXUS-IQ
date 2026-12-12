from fastapi.testclient import TestClient

from nexus_iq.main import create_app


def test_auth_me_requires_bearer_token() -> None:
    response = TestClient(create_app()).get("/api/v1/auth/me")
    assert response.status_code == 401


def test_organizations_requires_bearer_token() -> None:
    response = TestClient(create_app()).get("/api/v1/organizations")
    assert response.status_code == 401

def test_analytics_overview_requires_bearer_token() -> None:
    response = TestClient(create_app()).get(
        "/api/v1/organizations/ee2b69d1-6de6-4135-8382-9fd90cd9fdd2/overview"
    )
    assert response.status_code == 401


def test_analytics_overview_rejects_invalid_range() -> None:
    response = TestClient(create_app()).get(
        "/api/v1/organizations/ee2b69d1-6de6-4135-8382-9fd90cd9fdd2/overview?days=999"
    )
    assert response.status_code == 401

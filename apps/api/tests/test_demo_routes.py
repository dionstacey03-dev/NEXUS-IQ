from uuid import uuid4

from fastapi.testclient import TestClient

from nexus_iq.main import create_app


def test_demo_seed_endpoint_is_registered_and_requires_authentication() -> None:
    client = TestClient(create_app())
    path = f"/api/v1/organizations/{uuid4()}/demo-data/seed"

    response = client.post(path)

    assert response.status_code == 401
    assert "/api/v1/organizations/{organization_id}/demo-data/seed" in create_app().openapi()["paths"]

from uuid import uuid4

from fastapi.testclient import TestClient

from nexus_iq.main import create_app


def test_automation_list_requires_authentication() -> None:
    response = TestClient(create_app()).get(f"/api/v1/organizations/{uuid4()}/automations")
    assert response.status_code == 401


def test_automation_create_requires_authentication() -> None:
    response = TestClient(create_app()).post(
        f"/api/v1/organizations/{uuid4()}/automations",
        json={"name":"Review new leads","action_type":"create_audit_note","action_config":{"note":"Review"}},
    )
    assert response.status_code == 401


def test_automation_run_requires_authentication() -> None:
    response = TestClient(create_app()).post(f"/api/v1/organizations/{uuid4()}/automations/{uuid4()}/run")
    assert response.status_code == 401


def test_automation_history_requires_authentication() -> None:
    response = TestClient(create_app()).get(f"/api/v1/organizations/{uuid4()}/automation-runs")
    assert response.status_code == 401


def test_automation_delete_requires_authentication() -> None:
    response = TestClient(create_app()).delete(f"/api/v1/organizations/{uuid4()}/automations/{uuid4()}")
    assert response.status_code == 401

from fastapi.testclient import TestClient

from nexus_iq.core.config import Settings
from nexus_iq.main import create_app


def test_api_responses_include_baseline_security_headers(monkeypatch) -> None:
    monkeypatch.setattr(
        "nexus_iq.main.get_settings",
        lambda: Settings(api_v1_prefix="/api/v1", app_env="development"),
    )

    response = TestClient(create_app()).get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["permissions-policy"] == "camera=(), microphone=(), geolocation=()"
    assert "strict-transport-security" not in response.headers


def test_production_api_responses_include_hsts(monkeypatch) -> None:
    monkeypatch.setattr(
        "nexus_iq.main.get_settings",
        lambda: Settings(api_v1_prefix="/api/v1", app_env="production"),
    )

    response = TestClient(create_app()).get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"

from uuid import uuid4

from fastapi.testclient import TestClient

from nexus_iq.main import create_app


def test_content_calendar_requires_authentication() -> None:
    response = TestClient(create_app()).get(f"/api/v1/organizations/{uuid4()}/content")
    assert response.status_code == 401


def test_content_create_requires_authentication() -> None:
    response = TestClient(create_app()).post(
        f"/api/v1/organizations/{uuid4()}/content",
        json={"title": "Launch post", "channel": "linkedin", "scheduled_for": "2026-12-15T10:00:00Z"},
    )
    assert response.status_code == 401


def test_daily_metrics_requires_authentication() -> None:
    response = TestClient(create_app()).put(
        f"/api/v1/organizations/{uuid4()}/metrics/daily",
        json={"metric_date": "2026-12-12", "revenue": 1200, "spend": 100, "visitors": 200, "conversions": 10},
    )
    assert response.status_code == 401


def test_analytics_series_requires_authentication() -> None:
    response = TestClient(create_app()).get(f"/api/v1/organizations/{uuid4()}/analytics/series?days=30")
    assert response.status_code == 401

def test_campaign_performance_requires_authentication() -> None:
    response = TestClient(create_app()).get(
        f"/api/v1/organizations/{uuid4()}/campaigns/performance"
    )
    assert response.status_code == 401


def test_campaign_metric_write_requires_authentication() -> None:
    response = TestClient(create_app()).put(
        f"/api/v1/organizations/{uuid4()}/campaigns/{uuid4()}/metrics",
        json={"metric_date": "2026-12-12", "spend": 100, "impressions": 1000, "clicks": 50, "conversions": 5, "revenue": 500},
    )
    assert response.status_code == 401

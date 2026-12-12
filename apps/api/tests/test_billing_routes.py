from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from nexus_iq.api.routes.billing import DemoPlanChange, _require_admin, _validate_plan
from nexus_iq.main import create_app


def test_demo_plan_catalog_is_fixed_and_prices_are_illustrative() -> None:
    assert _validate_plan("starter") == {"name": "Starter", "monthly_price_lkr": 0}
    assert _validate_plan("growth") == {"name": "Growth", "monthly_price_lkr": 4900}
    assert _validate_plan("scale") == {"name": "Scale", "monthly_price_lkr": 12900}


def test_demo_plan_change_rejects_unknown_plan() -> None:
    with pytest.raises(HTTPException) as error:
        _validate_plan("enterprise")
    assert error.value.status_code == 422


def test_demo_plan_change_schema_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        DemoPlanChange(plan_id="growth", payment_token="not-allowed")


def test_demo_billing_mutations_require_owner_or_admin() -> None:
    _require_admin("owner")
    _require_admin("admin")
    with pytest.raises(HTTPException) as error:
        _require_admin("member")
    assert error.value.status_code == 403


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", "/billing", None),
        ("get", "/billing/entitlements", None),
        ("put", "/billing/plan", {"plan_id": "growth"}),
        ("post", "/billing/cancel", None),
        ("post", "/billing/reactivate", None),
    ],
)
def test_demo_billing_routes_require_authentication(method: str, path: str, payload: dict | None) -> None:
    client = TestClient(create_app())
    response = getattr(client, method)(
        f"/api/v1/organizations/{uuid4()}{path}",
        json=payload,
    ) if payload is not None else getattr(client, method)(f"/api/v1/organizations/{uuid4()}{path}")
    assert response.status_code == 401

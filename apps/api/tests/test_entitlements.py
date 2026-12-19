import pytest
from fastapi import HTTPException

from nexus_iq.services.entitlements import (
    PLAN_ENTITLEMENTS,
    build_entitlement_summary,
    enforce_resource_limit,
    require_permission,
)


def test_starter_plan_has_explicit_workspace_quotas() -> None:
    limits = PLAN_ENTITLEMENTS["starter"]["limits"]
    assert limits == {"leads": 100, "campaigns": 10, "automations": 3, "members": 2}


def test_growth_and_scale_plans_increase_resource_quotas() -> None:
    assert PLAN_ENTITLEMENTS["growth"]["limits"] == {
        "leads": 1000, "campaigns": 50, "automations": 25, "members": 10,
    }
    assert PLAN_ENTITLEMENTS["scale"]["limits"] == {
        "leads": None, "campaigns": None, "automations": None, "members": None,
    }


def test_enforce_resource_limit_allows_creation_below_quota() -> None:
    enforce_resource_limit("starter", "leads", 99)


def test_enforce_resource_limit_rejects_creation_at_quota() -> None:
    with pytest.raises(HTTPException) as error:
        enforce_resource_limit("starter", "leads", 100)
    assert error.value.status_code == 403
    assert error.value.detail["code"] == "PLAN_LIMIT_REACHED"


def test_scale_plan_has_unlimited_resource_limits() -> None:
    enforce_resource_limit("scale", "leads", 100000)


def test_cancelled_subscription_uses_starter_entitlements() -> None:
    summary = build_entitlement_summary("scale", "cancelled", {
        "leads": 100, "campaigns": 10, "automations": 3, "members": 2,
    })
    assert summary["plan_id"] == "starter"
    assert summary["subscription_status"] == "cancelled"
    assert summary["limits"]["leads"] == 100
    assert summary["effective_plan_id"] == "starter"


def test_entitlement_summary_reports_usage_and_remaining_capacity() -> None:
    summary = build_entitlement_summary("growth", "active", {
        "leads": 120, "campaigns": 12, "automations": 4,
    })
    assert summary["usage"]["leads"] == 120
    assert summary["remaining"]["leads"] == 880
    assert summary["features"]["growth_insights"] is True


def test_unknown_resource_is_rejected() -> None:
    with pytest.raises(ValueError):
        enforce_resource_limit("starter", "widgets", 0)


def test_member_limits_are_defined_for_each_plan() -> None:
    from nexus_iq.services.entitlements import enforce_member_limit

    enforce_member_limit("starter", 1)
    enforce_member_limit("growth", 9)
    enforce_member_limit("scale", 10000)


def test_member_limit_rejects_addition_at_plan_capacity() -> None:
    from nexus_iq.services.entitlements import enforce_member_limit

    with pytest.raises(HTTPException) as error:
        enforce_member_limit("starter", 2)
    assert error.value.status_code == 403
    assert error.value.detail["code"] == "PLAN_MEMBER_LIMIT_REACHED"


def test_role_permissions_distinguish_read_only_analyst_and_admin() -> None:
    require_permission("owner", "manage_members")
    require_permission("admin", "manage_members")
    require_permission("analyst", "view_analytics")
    require_permission("member", "manage_leads")
    with pytest.raises(HTTPException) as error:
        require_permission("analyst", "manage_leads")
    assert error.value.status_code == 403


@pytest.mark.parametrize("permission", ["manage_leads", "manage_campaigns", "manage_content", "manage_automations"])
def test_analyst_cannot_access_operational_modules(permission: str) -> None:
    with pytest.raises(HTTPException) as error:
        require_permission("analyst", permission)
    assert error.value.status_code == 403


@pytest.mark.parametrize("permission", ["manage_members", "manage_automations", "manage_settings"])
def test_member_cannot_access_administration_permissions(permission: str) -> None:
    with pytest.raises(HTTPException) as error:
        require_permission("member", permission)
    assert error.value.status_code == 403

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

PLAN_ENTITLEMENTS = {
    "starter": {
        "limits": {"leads": 100, "campaigns": 10, "automations": 3, "members": 2},
        "features": {"growth_insights": False},
    },
    "growth": {
        "limits": {"leads": 1000, "campaigns": 50, "automations": 25, "members": 10},
        "features": {"growth_insights": True},
    },
    "scale": {
        "limits": {"leads": None, "campaigns": None, "automations": None, "members": None},
        "features": {"growth_insights": True},
    },
}

RESOURCE_TABLES = {
    "leads": "leads",
    "campaigns": "marketing_campaigns",
    "automations": "automation_workflows",
    "members": "organization_members",
}


def effective_plan_id(plan_id: str, status: str) -> str:
    if plan_id not in PLAN_ENTITLEMENTS:
        raise ValueError("Unknown subscription plan")
    return plan_id if status == "active" else "starter"


def build_entitlement_summary(plan_id: str, status: str, usage: dict[str, int]) -> dict:
    effective_id = effective_plan_id(plan_id, status)
    plan = PLAN_ENTITLEMENTS[effective_id]
    limits = plan["limits"]
    remaining = {
        resource: None if limit is None else max(limit - usage.get(resource, 0), 0)
        for resource, limit in limits.items()
    }
    return {
        "plan_id": effective_id,
        "subscribed_plan_id": plan_id,
        "effective_plan_id": effective_id,
        "subscription_status": status,
        "limits": limits.copy(),
        "usage": {resource: usage.get(resource, 0) for resource in limits},
        "remaining": remaining,
        "features": plan["features"].copy(),
    }


def enforce_resource_limit(plan_id: str, resource: str, current_count: int) -> None:
    if resource not in RESOURCE_TABLES:
        raise ValueError("Unknown metered resource")
    if plan_id not in PLAN_ENTITLEMENTS:
        raise ValueError("Unknown subscription plan")
    limit = PLAN_ENTITLEMENTS[plan_id]["limits"][resource]
    if limit is not None and current_count >= limit:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PLAN_LIMIT_REACHED",
                "resource": resource,
                "plan_id": plan_id,
                "limit": limit,
                "current": current_count,
                "message": f"The {plan_id.title()} plan allows up to {limit} {resource}. Upgrade your plan to add more.",
            },
        )


def workspace_entitlement_summary(session: Session, organization_id: str) -> dict:
    subscription = session.execute(text("""
        SELECT plan_id, status FROM demo_subscriptions WHERE organization_id=:org
    """), {"org": organization_id}).mappings().first()
    plan_id = subscription["plan_id"] if subscription else "starter"
    status = subscription["status"] if subscription else "active"
    usage = {}
    for resource, table in RESOURCE_TABLES.items():
        usage[resource] = session.execute(
            text(f"SELECT COUNT(*) FROM {table} WHERE organization_id=:org"),
            {"org": organization_id},
        ).scalar_one()
    return build_entitlement_summary(plan_id, status, usage)


def enforce_workspace_capacity(session: Session, organization_id: str, resource: str) -> None:
    if resource not in RESOURCE_TABLES:
        raise ValueError("Unknown metered resource")
    # Serialize quota checks for one workspace so concurrent creates cannot overshoot a limit.
    session.execute(
        text("SELECT id FROM organizations WHERE id=:org FOR UPDATE"),
        {"org": organization_id},
    ).first()
    subscription = session.execute(text("""
        SELECT plan_id, status FROM demo_subscriptions WHERE organization_id=:org
    """), {"org": organization_id}).mappings().first()
    plan_id = subscription["plan_id"] if subscription and subscription["status"] == "active" else "starter"
    table = RESOURCE_TABLES[resource]
    count = session.execute(
        text(f"SELECT COUNT(*) FROM {table} WHERE organization_id=:org"),
        {"org": organization_id},
    ).scalar_one()
    enforce_resource_limit(plan_id, resource, count)


ROLE_PERMISSIONS = {
    "owner": {"manage_members", "manage_leads", "manage_campaigns", "manage_automations", "manage_content", "manage_settings", "view_analytics"},
    "admin": {"manage_members", "manage_leads", "manage_campaigns", "manage_automations", "manage_content", "manage_settings", "view_analytics"},
    "member": {"manage_leads", "manage_campaigns", "manage_content", "view_analytics"},
    "analyst": {"view_analytics"},
}


def require_permission(role: str, permission: str) -> None:
    if role not in ROLE_PERMISSIONS or permission not in ROLE_PERMISSIONS[role]:
        raise HTTPException(
            status_code=403,
            detail={"code": "PERMISSION_DENIED", "permission": permission,
                    "message": "Your workspace role does not allow this action."},
        )


def enforce_member_limit(plan_id: str, current_count: int) -> None:
    if plan_id not in PLAN_ENTITLEMENTS:
        raise ValueError("Unknown subscription plan")
    limit = PLAN_ENTITLEMENTS[plan_id]["limits"]["members"]
    if limit is not None and current_count >= limit:
        raise HTTPException(
            status_code=403,
            detail={"code": "PLAN_MEMBER_LIMIT_REACHED", "resource": "members",
                    "plan_id": plan_id, "limit": limit, "current": current_count,
                    "message": f"The {plan_id.title()} plan allows up to {limit} workspace members. Upgrade to add another member."},
        )

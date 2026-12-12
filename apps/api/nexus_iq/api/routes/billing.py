from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from nexus_iq.api.dependencies import get_tenant_session
from nexus_iq.core.database import set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user
from nexus_iq.services.entitlements import workspace_entitlement_summary

router = APIRouter(prefix="/organizations", tags=["demo billing"])

PLANS = {
    "starter": {"name": "Starter", "monthly_price_lkr": 0},
    "growth": {"name": "Growth", "monthly_price_lkr": 4900},
    "scale": {"name": "Scale", "monthly_price_lkr": 12900},
}


class DemoPlanChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan_id: str = Field(pattern="^(starter|growth|scale)$")


def _validate_plan(plan_id: str) -> dict:
    plan = PLANS.get(plan_id)
    if plan is None:
        raise HTTPException(status_code=422, detail="Choose a supported demo plan")
    return plan


def _require_admin(role: str) -> None:
    if role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only workspace owners and admins can manage billing")


def _workspace(session: Session, user: CurrentUser, organization_id: UUID, *, mutate: bool = False) -> str:
    member = session.execute(
        text("SELECT role FROM organization_members WHERE organization_id=:org AND auth_user_id=:user"),
        {"org": str(organization_id), "user": str(user.id)},
    ).mappings().first()
    if member is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    if mutate:
        _require_admin(member["role"])
    return member["role"]


def _serialize(row) -> dict:
    plan = _validate_plan(row["plan_id"])
    return {
        "organization_id": str(row["organization_id"]),
        "plan_id": row["plan_id"],
        "plan_name": plan["name"],
        "monthly_price_lkr": plan["monthly_price_lkr"],
        "status": row["status"],
        "demo_mode": bool(row["demo_mode"]),
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
    }


@router.get("/{organization_id}/billing", summary="Get the workspace demo subscription")
def get_demo_subscription(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id)
    session.execute(text("""
        INSERT INTO demo_subscriptions (organization_id, plan_id, status, demo_mode, updated_by_user_id)
        VALUES (:org, 'starter', 'active', true, :user)
        ON CONFLICT (organization_id) DO NOTHING
    """), {"org": str(organization_id), "user": str(user.id)})
    row = session.execute(text("""
        SELECT organization_id, plan_id, status, demo_mode, updated_at
        FROM demo_subscriptions WHERE organization_id=:org
    """), {"org": str(organization_id)}).mappings().one()
    session.commit()
    return _serialize(row)


@router.put("/{organization_id}/billing/plan", summary="Change the simulated demo plan")
def change_demo_plan(
    organization_id: UUID,
    payload: DemoPlanChange,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id, mutate=True)
    _validate_plan(payload.plan_id)
    row = session.execute(text("""
        INSERT INTO demo_subscriptions (organization_id, plan_id, status, demo_mode, updated_by_user_id)
        VALUES (:org, :plan, 'active', true, :user)
        ON CONFLICT (organization_id) DO UPDATE
        SET plan_id=EXCLUDED.plan_id, status='active', updated_by_user_id=EXCLUDED.updated_by_user_id,
            updated_at=now()
        RETURNING organization_id, plan_id, status, demo_mode, updated_at
    """), {"org": str(organization_id), "plan": payload.plan_id, "user": str(user.id)}).mappings().one()
    session.commit()
    return _serialize(row)


@router.post("/{organization_id}/billing/cancel", summary="Cancel the simulated demo subscription")
def cancel_demo_subscription(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id, mutate=True)
    row = session.execute(text("""
        UPDATE demo_subscriptions SET status='cancelled', updated_by_user_id=:user, updated_at=now()
        WHERE organization_id=:org
        RETURNING organization_id, plan_id, status, demo_mode, updated_at
    """), {"org": str(organization_id), "user": str(user.id)}).mappings().first()
    if row is None:
        session.rollback()
        raise HTTPException(status_code=404, detail="Demo subscription not found")
    session.commit()
    return _serialize(row)


@router.post("/{organization_id}/billing/reactivate", summary="Reactivate the simulated demo subscription")
def reactivate_demo_subscription(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id, mutate=True)
    row = session.execute(text("""
        UPDATE demo_subscriptions SET status='active', updated_by_user_id=:user, updated_at=now()
        WHERE organization_id=:org
        RETURNING organization_id, plan_id, status, demo_mode, updated_at
    """), {"org": str(organization_id), "user": str(user.id)}).mappings().first()
    if row is None:
        session.rollback()
        raise HTTPException(status_code=404, detail="Demo subscription not found")
    session.commit()
    return _serialize(row)



@router.get("/{organization_id}/billing/entitlements", summary="Get current workspace plan limits and usage")
def get_workspace_entitlements(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id)
    result = workspace_entitlement_summary(session, str(organization_id))
    session.commit()
    return result

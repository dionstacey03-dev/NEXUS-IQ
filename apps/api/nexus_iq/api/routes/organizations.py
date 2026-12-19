import re
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from nexus_iq.api.dependencies import get_tenant_session
from nexus_iq.core.database import set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user

router = APIRouter(prefix="/organizations", tags=["organizations"])


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    currency: str = Field(default="LKR", pattern="^[A-Z]{3}$")

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class OrganizationSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    currency: str = Field(pattern="^[A-Z]{3}$")


def make_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:70].strip("-") or "workspace"


@router.get("", summary="List organizations for the current user")
def list_organizations(
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> list[dict[str, str]]:
    rows = session.execute(
        text("""
            SELECT o.id, o.name, o.slug, o.currency, m.role
            FROM organizations o
            JOIN organization_members m ON m.organization_id = o.id
            WHERE m.auth_user_id = :user_id
            ORDER BY o.created_at ASC
        """),
        {"user_id": str(user.id)},
    ).mappings().all()
    return [
        {"id": str(row["id"]), "name": row["name"], "slug": row["slug"],
         "currency": row["currency"], "role": row["role"]}
        for row in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED, summary="Create an organization workspace")
def create_organization(
    payload: OrganizationCreate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict[str, str]:
    organization_id = uuid4()
    name = payload.name.strip()
    slug = make_slug(name)
    try:
        session.execute(
            text("""
                INSERT INTO organizations (id, name, slug, currency, created_by_user_id)
                VALUES (:id, :name, :slug, :currency, :user_id)
            """),
            {"id": str(organization_id), "name": name, "slug": slug,
             "currency": payload.currency, "user_id": str(user.id)},
        )
        session.execute(
            text("""
                INSERT INTO organization_members (organization_id, auth_user_id, role)
                VALUES (:organization_id, :user_id, 'owner')
            """),
            {"organization_id": str(organization_id), "user_id": str(user.id)},
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="A workspace with this name already exists. Try a different name.") from None
    return {"id": str(organization_id), "name": name, "slug": slug,
            "currency": payload.currency, "role": "owner"}


@router.patch("/{organization_id}/settings", summary="Update workspace settings")
def update_organization_settings(
    organization_id: UUID,
    payload: OrganizationSettingsUpdate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict[str, str]:
    membership = session.execute(
        text("""
            SELECT role FROM organization_members
            WHERE organization_id=:org AND auth_user_id=:user
        """),
        {"org": str(organization_id), "user": str(user.id)},
    ).mappings().first()
    if membership is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if membership["role"] not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only workspace owners and admins can change settings")
    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    row = session.execute(
        text("""
            UPDATE organizations SET currency=:currency, updated_at=now()
            WHERE id=:org
            RETURNING id, name, slug, currency
        """),
        {"currency": payload.currency, "org": str(organization_id)},
    ).mappings().first()
    if row is None:
        session.rollback()
        raise HTTPException(status_code=404, detail="Workspace not found")
    session.commit()
    return {key: str(row[key]) for key in ("id", "name", "slug", "currency")}


class WorkspaceMemberCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: UUID
    role: str = Field(default="member", pattern="^(admin|analyst|member)$")


class WorkspaceMemberUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(pattern="^(admin|analyst|member)$")


def _member_manager(session: Session, user: CurrentUser, organization_id: UUID) -> str:
    member = session.execute(
        text("SELECT role FROM organization_members WHERE organization_id=:org AND auth_user_id=:user"),
        {"org": str(organization_id), "user": str(user.id)},
    ).mappings().first()
    if member is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    if member["role"] not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only workspace owners and admins can manage members")
    return member["role"]


@router.get("/{organization_id}/members", summary="List workspace members")
def list_workspace_members(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    member = session.execute(
        text("SELECT 1 FROM organization_members WHERE organization_id=:org AND auth_user_id=:user"),
        {"org": str(organization_id), "user": str(user.id)},
    ).first()
    if member is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    rows = session.execute(text("""
        SELECT id, auth_user_id, role, created_at
        FROM organization_members WHERE organization_id=:org
        ORDER BY CASE role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, created_at
    """), {"org": str(organization_id)}).mappings().all()
    entitlement = session.execute(text("""
        SELECT plan_id, status FROM demo_subscriptions WHERE organization_id=:org
    """), {"org": str(organization_id)}).mappings().first()
    plan_id = entitlement["plan_id"] if entitlement and entitlement["status"] == "active" else "starter"
    from nexus_iq.services.entitlements import PLAN_ENTITLEMENTS
    return {
        "data": [{
            "id": str(row["id"]), "user_id": str(row["auth_user_id"]),
            "role": row["role"], "created_at": row["created_at"].isoformat(),
            "is_current_user": str(row["auth_user_id"]) == str(user.id),
        } for row in rows],
        "member_count": len(rows),
        "member_limit": PLAN_ENTITLEMENTS[plan_id]["limits"]["members"],
        "plan_id": plan_id,
    }


@router.post("/{organization_id}/members", status_code=status.HTTP_201_CREATED, summary="Add an existing account to the workspace")
def add_workspace_member(
    organization_id: UUID,
    payload: WorkspaceMemberCreate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="Direct user-ID additions are disabled. Invite a verified email address instead.",
    )
    manager_role = _member_manager(session, user, organization_id)
    if payload.role == "admin" and manager_role != "owner":
        raise HTTPException(status_code=403, detail="Only the workspace owner can assign the admin role")
    if str(payload.user_id) == str(user.id):
        raise HTTPException(status_code=409, detail="You are already a workspace member")
    session.execute(text("SELECT id FROM organizations WHERE id=:org FOR UPDATE"), {"org": str(organization_id)}).first()
    existing = session.execute(text("""
        SELECT id FROM organization_members
        WHERE organization_id=:org AND auth_user_id=:new_user
    """), {"org": str(organization_id), "new_user": str(payload.user_id)}).first()
    if existing:
        raise HTTPException(status_code=409, detail="This account is already a workspace member")
    from nexus_iq.services.entitlements import enforce_member_limit
    subscription = session.execute(text("""
        SELECT plan_id, status FROM demo_subscriptions WHERE organization_id=:org
    """), {"org": str(organization_id)}).mappings().first()
    plan_id = subscription["plan_id"] if subscription and subscription["status"] == "active" else "starter"
    count = session.execute(text("SELECT COUNT(*) FROM organization_members WHERE organization_id=:org"),
                            {"org": str(organization_id)}).scalar_one()
    enforce_member_limit(plan_id, count)
    row = session.execute(text("""
        INSERT INTO organization_members (organization_id, auth_user_id, role)
        VALUES (:org, :new_user, :role)
        RETURNING id, auth_user_id, role, created_at
    """), {"org": str(organization_id), "new_user": str(payload.user_id), "role": payload.role}).mappings().first()
    session.commit()
    return {"id": str(row["id"]), "user_id": str(row["auth_user_id"]),
            "role": row["role"], "created_at": row["created_at"].isoformat()}


@router.patch("/{organization_id}/members/{member_id}", summary="Change a workspace member role")
def update_workspace_member(
    organization_id: UUID,
    member_id: UUID,
    payload: WorkspaceMemberUpdate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    manager_role = _member_manager(session, user, organization_id)
    target = session.execute(text("""
        SELECT id, auth_user_id, role FROM organization_members
        WHERE id=:member AND organization_id=:org FOR UPDATE
    """), {"member": str(member_id), "org": str(organization_id)}).mappings().first()
    if target is None:
        raise HTTPException(status_code=404, detail="Workspace member not found")
    if target["role"] == "owner":
        raise HTTPException(status_code=403, detail="The workspace owner role cannot be changed")
    if payload.role == "admin" and manager_role != "owner":
        raise HTTPException(status_code=403, detail="Only the workspace owner can assign the admin role")
    if target["role"] == "admin" and manager_role != "owner":
        raise HTTPException(status_code=403, detail="Only the workspace owner can change an admin role")
    row = session.execute(text("""
        UPDATE organization_members SET role=:role
        WHERE id=:member AND organization_id=:org
        RETURNING id, auth_user_id, role, created_at
    """), {"role": payload.role, "member": str(member_id), "org": str(organization_id)}).mappings().one()
    session.commit()
    return {"id": str(row["id"]), "user_id": str(row["auth_user_id"]),
            "role": row["role"], "created_at": row["created_at"].isoformat()}


@router.delete("/{organization_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a workspace member")
def remove_workspace_member(
    organization_id: UUID,
    member_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> Response:
    manager_role = _member_manager(session, user, organization_id)
    target = session.execute(text("""
        SELECT id, auth_user_id, role FROM organization_members
        WHERE id=:member AND organization_id=:org FOR UPDATE
    """), {"member": str(member_id), "org": str(organization_id)}).mappings().first()
    if target is None:
        raise HTTPException(status_code=404, detail="Workspace member not found")
    if target["role"] == "owner":
        raise HTTPException(status_code=403, detail="The workspace owner cannot be removed")
    if target["role"] == "admin" and manager_role != "owner":
        raise HTTPException(status_code=403, detail="Only the workspace owner can remove an admin")
    session.execute(text("DELETE FROM organization_members WHERE id=:member AND organization_id=:org"),
                    {"member": str(member_id), "org": str(organization_id)})
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

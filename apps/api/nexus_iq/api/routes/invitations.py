import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from nexus_iq.api.dependencies import get_tenant_session
from nexus_iq.api.routes.organizations import _member_manager
from nexus_iq.core.config import get_settings
from nexus_iq.core.database import set_invitation_email_context, set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user
from nexus_iq.services.email import EmailDeliveryError, send_workspace_invitation
from nexus_iq.services.entitlements import enforce_member_limit
from nexus_iq.services.invitations import (
    create_invitation_token,
    hash_invitation_token,
    normalize_invitation_email,
    require_verified_email,
)

router = APIRouter(prefix="/organizations", tags=["workspace invitations"])
INVITATION_LIFETIME_DAYS = 7
logger = logging.getLogger(__name__)


class WorkspaceInvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    role: str = Field(default="member", pattern="^(admin|analyst|member)$")

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        try:
            return normalize_invitation_email(value)
        except ValueError as error:
            raise ValueError(str(error)) from None


def _workspace_capacity(
    session: Session,
    organization_id: UUID,
    *,
    exclude_invitation_id: UUID | None = None,
) -> None:
    subscription = session.execute(
        text("SELECT plan_id, status FROM demo_subscriptions WHERE organization_id=:org"),
        {"org": str(organization_id)},
    ).mappings().first()
    plan_id = subscription["plan_id"] if subscription and subscription["status"] == "active" else "starter"
    members = session.execute(
        text("SELECT COUNT(*) FROM organization_members WHERE organization_id=:org"),
        {"org": str(organization_id)},
    ).scalar_one()
    pending = session.execute(
        text("""
            SELECT COUNT(*) FROM workspace_invitations
            WHERE organization_id=:org AND status='pending' AND expires_at > now()
              AND (:exclude_id IS NULL OR id <> :exclude_id)
        """),
        {"org": str(organization_id), "exclude_id": str(exclude_invitation_id) if exclude_invitation_id else None},
    ).scalar_one()
    enforce_member_limit(plan_id, members + pending)


@router.get("/{organization_id}/invitations", summary="List pending workspace invitations")
def list_workspace_invitations(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _member_manager(session, user, organization_id)
    rows = session.execute(
        text("""
            SELECT id, invited_email, role, status, created_at, expires_at
            FROM workspace_invitations
            WHERE organization_id=:org AND status='pending' AND expires_at > now()
            ORDER BY created_at DESC
        """),
        {"org": str(organization_id)},
    ).mappings().all()
    return {
        "data": [
            {
                "id": str(row["id"]),
                "email": row["invited_email"],
                "role": row["role"],
                "status": row["status"],
                "created_at": row["created_at"].isoformat(),
                "expires_at": row["expires_at"].isoformat(),
            }
            for row in rows
        ]
    }


@router.post("/{organization_id}/invitations", status_code=status.HTTP_201_CREATED, summary="Invite a verified email address")
def create_workspace_invitation(
    organization_id: UUID,
    payload: WorkspaceInvitationCreate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    if not user.email_verified:
        raise HTTPException(status_code=403, detail="Verify your Neon Auth email before inviting teammates.")
    manager_role = _member_manager(session, user, organization_id)
    if payload.role == "admin" and manager_role != "owner":
        raise HTTPException(status_code=403, detail="Only the workspace owner can invite an admin")
    if user.email and normalize_invitation_email(user.email) == payload.email:
        raise HTTPException(status_code=409, detail="You are already a workspace member")
    session.execute(
        text("SELECT id FROM organizations WHERE id=:org FOR UPDATE"),
        {"org": str(organization_id)},
    ).first()
    session.execute(
        text("""
            UPDATE workspace_invitations
            SET status='revoked', revoked_at=now()
            WHERE organization_id=:org AND lower(invited_email)=:email
              AND status='pending' AND expires_at <= now()
        """),
        {"org": str(organization_id), "email": payload.email},
    )
    _workspace_capacity(session, organization_id)
    settings = get_settings()
    # Read the workspace name while the transaction-local tenant RLS context is active.
    organization_name = "your workspace"
    if settings.email_delivery_enabled:
        organization_name = session.execute(
            text("SELECT name FROM organizations WHERE id=:org"),
            {"org": str(organization_id)},
        ).scalar_one_or_none() or organization_name
    token, token_hash = create_invitation_token()
    expires_at = datetime.now(UTC) + timedelta(days=INVITATION_LIFETIME_DAYS)
    try:
        row = session.execute(
            text("""
                INSERT INTO workspace_invitations
                    (organization_id, invited_email, role, token_hash, invited_by_user_id, expires_at)
                VALUES (:org, :email, :role, :token_hash, :inviter, :expires_at)
                RETURNING id, invited_email, role, expires_at
            """),
            {
                "org": str(organization_id),
                "email": payload.email,
                "role": payload.role,
                "token_hash": token_hash,
                "inviter": str(user.id),
                "expires_at": expires_at,
            },
        ).mappings().one()
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="A pending invitation already exists for this email address.",
        ) from None
    origin = (settings.frontend_url or settings.cors_origins[0]).rstrip("/")
    invitation_url = f"{origin}/?invite={token}"
    delivery = "share_link"
    message = "Copy and share the secure invitation link with the invited person."
    if settings.email_delivery_enabled:
        try:
            send_workspace_invitation(
                api_key=settings.resend_api_key or "",
                from_email=settings.email_from or "",
                to_email=row["invited_email"],
                organization_name=organization_name,
                role=row["role"],
                invitation_url=invitation_url,
                expires_at=row["expires_at"].isoformat(),
                idempotency_key=f"workspace-invite/{row['id']}",
                reply_to=settings.email_reply_to,
            )
            delivery = "sent"
            message = "The invitation email was sent successfully."
        except EmailDeliveryError:
            logger.warning("Workspace invitation email delivery failed for invitation %s", row["id"])
            message = "Email delivery failed. Copy and share the secure invitation link instead."
    return {
        "id": str(row["id"]),
        "email": row["invited_email"],
        "role": row["role"],
        "expires_at": row["expires_at"].isoformat(),
        "invitation_url": invitation_url,
        "delivery": delivery,
        "message": message,
    }


@router.delete("/{organization_id}/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Revoke a pending invitation")
def revoke_workspace_invitation(
    organization_id: UUID,
    invitation_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> None:
    _member_manager(session, user, organization_id)
    result = session.execute(
        text("""
            UPDATE workspace_invitations
            SET status='revoked', revoked_at=now()
            WHERE id=:id AND organization_id=:org AND status='pending'
        """),
        {"id": str(invitation_id), "org": str(organization_id)},
    )
    if result.rowcount != 1:
        session.rollback()
        raise HTTPException(status_code=404, detail="Pending invitation not found")
    session.commit()


@router.post("/invitations/{token}/accept", summary="Accept a workspace invitation")
def accept_workspace_invitation(
    token: str,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    verified_email = require_verified_email(
        email=user.email,
        email_verified=user.email_verified,
    )
    set_tenant_context(session, user_id=str(user.id))
    set_invitation_email_context(session, email=verified_email)
    invitation = session.execute(
        text("""
            SELECT id, organization_id, invited_email, role
            FROM workspace_invitations
            WHERE token_hash=:token_hash
              AND status='pending'
              AND expires_at > now()
            FOR UPDATE
        """),
        {"token_hash": hash_invitation_token(token)},
    ).mappings().first()
    if invitation is None or invitation["invited_email"] != verified_email:
        session.rollback()
        raise HTTPException(status_code=404, detail="A valid invitation for your verified email was not found.")
    organization_id = invitation["organization_id"]
    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    session.execute(
        text("SELECT id FROM organizations WHERE id=:org FOR UPDATE"),
        {"org": str(organization_id)},
    ).first()
    existing = session.execute(
        text("""
            SELECT id FROM organization_members
            WHERE organization_id=:org AND auth_user_id=:user
        """),
        {"org": str(organization_id), "user": str(user.id)},
    ).first()
    if existing:
        session.rollback()
        raise HTTPException(status_code=409, detail="You are already a member of this workspace.")
    _workspace_capacity(session, organization_id, exclude_invitation_id=invitation["id"])
    session.execute(
        text("""
            INSERT INTO organization_members (organization_id, auth_user_id, role)
            VALUES (:org, :user, :role)
        """),
        {"org": str(organization_id), "user": str(user.id), "role": invitation["role"]},
    )
    session.execute(
        text("""
            UPDATE workspace_invitations
            SET status='accepted', accepted_by_user_id=:user, accepted_at=now()
            WHERE id=:id AND status='pending'
        """),
        {"id": str(invitation["id"]), "user": str(user.id)},
    )
    session.commit()
    return {
        "organization_id": str(organization_id),
        "role": invitation["role"],
        "message": "Workspace invitation accepted.",
    }

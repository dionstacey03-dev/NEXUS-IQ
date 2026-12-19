from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from nexus_iq.api.dependencies import get_tenant_session
from nexus_iq.core.database import set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user
from nexus_iq.services.automation_engine import dispatch_lead_event
from nexus_iq.services.entitlements import enforce_workspace_capacity, require_permission

router = APIRouter(prefix="/organizations", tags=["CRM"])


class LeadCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: str | None = Field(default=None, max_length=320)
    company: str | None = Field(default=None, max_length=160)
    source: str | None = Field(default=None, max_length=80)
    status: str = Field(default="new", pattern="^(new|qualified|contacted|converted|lost)$")
    score: int = Field(default=0, ge=0, le=100)


class LeadUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    email: str | None = Field(default=None, max_length=320)
    company: str | None = Field(default=None, max_length=160)
    source: str | None = Field(default=None, max_length=80)
    status: str | None = Field(default=None, pattern="^(new|qualified|contacted|converted|lost)$")
    score: int | None = Field(default=None, ge=0, le=100)


class CampaignCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    channel: str = Field(min_length=2, max_length=40)
    status: str = Field(default="draft", pattern="^(draft|scheduled|active|paused|completed)$")
    budget: Decimal = Field(default=Decimal(0), ge=0, max_digits=14, decimal_places=2)
    starts_at: date | None = None
    ends_at: date | None = None


class CampaignUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=2, max_length=160)
    channel: str | None = Field(default=None, min_length=2, max_length=40)
    status: str | None = Field(default=None, pattern="^(draft|scheduled|active|paused|completed)$")
    budget: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    starts_at: date | None = None
    ends_at: date | None = None


def _set_workspace(session: Session, user: CurrentUser, organization_id: UUID, permission: str | None = None) -> None:
    member = session.execute(
        text("SELECT role FROM organization_members WHERE organization_id=:org AND auth_user_id=:user"),
        {"org": str(organization_id), "user": str(user.id)},
    ).mappings().first()
    if member is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    if permission:
        require_permission(member["role"], permission)


def _page(rows, total: int, page: int, page_size: int) -> dict:
    return {"data": [dict(row) for row in rows], "pagination": {
        "page": page, "page_size": page_size, "total_items": total,
        "total_pages": (total + page_size - 1) // page_size,
    }}


@router.get("/{organization_id}/leads")
def list_leads(
    organization_id: UUID, page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    search: str | None = Query(None, max_length=160),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _set_workspace(session, user, organization_id, "manage_leads")
    where = ["organization_id=:org"]
    params: dict = {"org": str(organization_id), "limit": page_size, "offset": (page - 1) * page_size}
    if status_filter:
        where.append("status=:status")
        params["status"] = status_filter
    if search:
        where.append("(full_name ILIKE :search OR email ILIKE :search OR company ILIKE :search)")
        params["search"] = f"%{search}%"
    clause = " AND ".join(where)
    total = session.execute(text(f"SELECT COUNT(*) FROM leads WHERE {clause}"), params).scalar_one()
    rows = session.execute(text(f"""
        SELECT id, full_name, email, company, source, status, score, created_at, updated_at
        FROM leads WHERE {clause} ORDER BY created_at DESC LIMIT :limit OFFSET :offset
    """), params).mappings().all()
    return _page(rows, total, page, page_size)


@router.post("/{organization_id}/leads", status_code=status.HTTP_201_CREATED)
def create_lead(
    organization_id: UUID, payload: LeadCreate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _set_workspace(session, user, organization_id, "manage_leads")
    enforce_workspace_capacity(session, str(organization_id), "leads")
    lead_id = uuid4()
    row = session.execute(text("""
        INSERT INTO leads (id, organization_id, full_name, email, company, source, status, score)
        VALUES (:id, :org, :full_name, :email, :company, :source, :status, :score)
        RETURNING id, full_name, email, company, source, status, score, created_at, updated_at
    """), {"id": str(lead_id), "org": str(organization_id), **payload.model_dump()}).mappings().one()
    dispatch_lead_event(session, organization_id=organization_id, user_id=user.id,
                        event_type="lead_created", lead_id=lead_id, current_status=row["status"])
    session.commit()
    return dict(row)


@router.patch("/{organization_id}/leads/{lead_id}")
def update_lead(
    organization_id: UUID, lead_id: UUID, payload: LeadUpdate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _set_workspace(session, user, organization_id, "manage_leads")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")
    previous = session.execute(text("SELECT status FROM leads WHERE id=:id AND organization_id=:org"),
                               {"id": str(lead_id), "org": str(organization_id)}).mappings().first()
    if previous is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    assignments = ", ".join(f"{key}=:{key}" for key in changes)
    row = session.execute(text(f"""
        UPDATE leads SET {assignments}, updated_at=now()
        WHERE id=:id AND organization_id=:org
        RETURNING id, full_name, email, company, source, status, score, created_at, updated_at
    """), {**changes, "id": str(lead_id), "org": str(organization_id)}).mappings().first()
    if row is None:
        session.rollback()
        raise HTTPException(status_code=404, detail="Lead not found")
    if "status" in changes and changes["status"] != previous["status"]:
        dispatch_lead_event(session, organization_id=organization_id, user_id=user.id,
                            event_type="lead_status_changed", lead_id=lead_id,
                            previous_status=previous["status"], current_status=row["status"])
    session.commit()
    return dict(row)


@router.delete("/{organization_id}/leads/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lead(
    organization_id: UUID, lead_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> Response:
    _set_workspace(session, user, organization_id, "manage_leads")
    result = session.execute(text("DELETE FROM leads WHERE id=:id AND organization_id=:org"),
                             {"id": str(lead_id), "org": str(organization_id)})
    if result.rowcount == 0:
        session.rollback()
        raise HTTPException(status_code=404, detail="Lead not found")
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{organization_id}/campaigns")
def list_campaigns(
    organization_id: UUID, page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _set_workspace(session, user, organization_id, "manage_campaigns")
    where = ["organization_id=:org"]
    params: dict = {"org": str(organization_id), "limit": page_size, "offset": (page - 1) * page_size}
    if status_filter:
        where.append("status=:status")
        params["status"] = status_filter
    clause = " AND ".join(where)
    total = session.execute(text(f"SELECT COUNT(*) FROM marketing_campaigns WHERE {clause}"), params).scalar_one()
    rows = session.execute(text(f"""
        SELECT id, name, channel, status, budget, starts_at, ends_at, created_at, updated_at
        FROM marketing_campaigns WHERE {clause}
        ORDER BY created_at DESC LIMIT :limit OFFSET :offset
    """), params).mappings().all()
    return _page(rows, total, page, page_size)


@router.post("/{organization_id}/campaigns", status_code=status.HTTP_201_CREATED)
def create_campaign(
    organization_id: UUID, payload: CampaignCreate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _set_workspace(session, user, organization_id, "manage_campaigns")
    enforce_workspace_capacity(session, str(organization_id), "campaigns")
    if payload.starts_at and payload.ends_at and payload.ends_at < payload.starts_at:
        raise HTTPException(status_code=422, detail="Campaign end date must be on or after its start date")
    row = session.execute(text("""
        INSERT INTO marketing_campaigns (organization_id, name, channel, status, budget, starts_at, ends_at)
        VALUES (:org, :name, :channel, :status, :budget, :starts_at, :ends_at)
        RETURNING id, name, channel, status, budget, starts_at, ends_at, created_at, updated_at
    """), {"org": str(organization_id), **payload.model_dump()}).mappings().one()
    session.commit()
    return dict(row)


@router.patch("/{organization_id}/campaigns/{campaign_id}")
def update_campaign(
    organization_id: UUID, campaign_id: UUID, payload: CampaignUpdate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _set_workspace(session, user, organization_id, "manage_campaigns")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")
    current = session.execute(text("""
        SELECT starts_at, ends_at FROM marketing_campaigns
        WHERE id=:id AND organization_id=:org
    """), {"id": str(campaign_id), "org": str(organization_id)}).mappings().first()
    if current is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    start = changes.get("starts_at", current["starts_at"])
    end = changes.get("ends_at", current["ends_at"])
    if start and end and end < start:
        raise HTTPException(status_code=422, detail="Campaign end date must be on or after its start date")
    assignments = ", ".join(f"{key}=:{key}" for key in changes)
    row = session.execute(text(f"""
        UPDATE marketing_campaigns SET {assignments}, updated_at=now()
        WHERE id=:id AND organization_id=:org
        RETURNING id, name, channel, status, budget, starts_at, ends_at, created_at, updated_at
    """), {**changes, "id": str(campaign_id), "org": str(organization_id)}).mappings().one()
    session.commit()
    return dict(row)


@router.delete("/{organization_id}/campaigns/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_campaign(
    organization_id: UUID, campaign_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> Response:
    _set_workspace(session, user, organization_id, "manage_campaigns")
    result = session.execute(text("DELETE FROM marketing_campaigns WHERE id=:id AND organization_id=:org"),
                             {"id": str(campaign_id), "org": str(organization_id)})
    if result.rowcount == 0:
        session.rollback()
        raise HTTPException(status_code=404, detail="Campaign not found")
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

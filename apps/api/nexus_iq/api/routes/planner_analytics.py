from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from nexus_iq.api.dependencies import get_tenant_session
from nexus_iq.core.database import set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user
from nexus_iq.services.entitlements import require_permission

router = APIRouter(prefix="/organizations", tags=["content and analytics"])


class ContentCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    body: str | None = Field(default=None, max_length=20000)
    channel: str = Field(min_length=2, max_length=40)
    status: str = Field(default="idea", pattern="^(idea|draft|review|scheduled|published|cancelled)$")
    scheduled_for: datetime | None = None


class ContentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=2, max_length=180)
    body: str | None = Field(default=None, max_length=20000)
    channel: str | None = Field(default=None, min_length=2, max_length=40)
    status: str | None = Field(default=None, pattern="^(idea|draft|review|scheduled|published|cancelled)$")
    scheduled_for: datetime | None = None


class DailyMetricsInput(BaseModel):
    metric_date: date
    revenue: Decimal = Field(default=Decimal(0), ge=0, max_digits=14, decimal_places=2)
    spend: Decimal = Field(default=Decimal(0), ge=0, max_digits=14, decimal_places=2)
    visitors: int = Field(default=0, ge=0, le=2_000_000_000)
    conversions: int = Field(default=0, ge=0, le=2_000_000_000)


def _workspace(session: Session, user: CurrentUser, organization_id: UUID, permission: str | None = None) -> None:
    member = session.execute(
        text("SELECT role FROM organization_members WHERE organization_id=:org AND auth_user_id=:user"),
        {"org": str(organization_id), "user": str(user.id)},
    ).mappings().first()
    if member is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    if permission:
        require_permission(member["role"], permission)


def _audit(session: Session, org: UUID, user: CurrentUser, action: str, resource: str, resource_id: UUID, metadata: dict | None = None) -> None:
    session.execute(text("""
        INSERT INTO audit_logs (organization_id, actor_user_id, action, resource_type, resource_id, metadata)
        VALUES (:org, :actor, :action, :resource, :resource_id, CAST(:metadata AS jsonb))
    """), {"org": str(org), "actor": str(user.id), "action": action, "resource": resource,
           "resource_id": str(resource_id), "metadata": __import__("json").dumps(metadata or {})})


@router.get("/{organization_id}/content")
def list_content(
    organization_id: UUID,
    start: datetime | None = None,
    end: datetime | None = None,
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id, "manage_content")
    filters = ["organization_id=:org"]
    params: dict = {"org": str(organization_id), "limit": page_size, "offset": (page-1)*page_size}
    if start:
        filters.append("(scheduled_for IS NULL OR scheduled_for >= :start)")
        params["start"] = start
    if end:
        filters.append("(scheduled_for IS NULL OR scheduled_for <= :end)")
        params["end"] = end
    if status_filter:
        filters.append("status=:status")
        params["status"] = status_filter
    clause = " AND ".join(filters)
    total = session.execute(text(f"SELECT COUNT(*) FROM content_items WHERE {clause}"), params).scalar_one()
    rows = session.execute(text(f"""
        SELECT id,title,body,channel,status,scheduled_for,published_at,created_at,updated_at
        FROM content_items WHERE {clause}
        ORDER BY scheduled_for NULLS LAST, created_at DESC LIMIT :limit OFFSET :offset
    """), params).mappings().all()
    return {"data":[dict(row) for row in rows],"pagination":{"page":page,"page_size":page_size,"total_items":total,"total_pages":(total+page_size-1)//page_size}}


@router.post("/{organization_id}/content", status_code=status.HTTP_201_CREATED)
def create_content(
    organization_id: UUID, payload: ContentCreate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id, "manage_content")
    item_id = uuid4()
    published_at = datetime.now(UTC) if payload.status == "published" else None
    row = session.execute(text("""
        INSERT INTO content_items (id,organization_id,title,body,channel,status,scheduled_for,published_at,created_by_user_id)
        VALUES (:id,:org,:title,:body,:channel,:status,:scheduled,:published,:user)
        RETURNING id,title,body,channel,status,scheduled_for,published_at,created_at,updated_at
    """), {"id":str(item_id),"org":str(organization_id),"title":payload.title,"body":payload.body,
           "channel":payload.channel,"status":payload.status,"scheduled":payload.scheduled_for,
           "published":published_at,"user":str(user.id)}).mappings().one()
    _audit(session,organization_id,user,"content.created","content_item",item_id,{"channel":payload.channel})
    session.commit()
    return dict(row)


@router.patch("/{organization_id}/content/{content_id}")
def update_content(
    organization_id: UUID, content_id: UUID, payload: ContentUpdate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id, "manage_content")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422,detail="Provide at least one field to update")
    if changes.get("status") == "published":
        changes["published_at"] = datetime.now(UTC)
    assignments = ",".join(f"{key}=:{key}" for key in changes)
    row = session.execute(text(f"""
        UPDATE content_items SET {assignments},updated_at=now()
        WHERE id=:id AND organization_id=:org
        RETURNING id,title,body,channel,status,scheduled_for,published_at,created_at,updated_at
    """),{**changes,"id":str(content_id),"org":str(organization_id)}).mappings().first()
    if row is None:
        session.rollback()
        raise HTTPException(status_code=404,detail="Content item not found")
    _audit(session,organization_id,user,"content.updated","content_item",content_id,{"fields":list(changes)})
    session.commit()
    return dict(row)


@router.delete("/{organization_id}/content/{content_id}",status_code=status.HTTP_204_NO_CONTENT)
def delete_content(
    organization_id: UUID, content_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> Response:
    _workspace(session, user, organization_id, "manage_content")
    result=session.execute(text("DELETE FROM content_items WHERE id=:id AND organization_id=:org"),{"id":str(content_id),"org":str(organization_id)})
    if result.rowcount == 0:
        session.rollback()
        raise HTTPException(status_code=404,detail="Content item not found")
    _audit(session,organization_id,user,"content.deleted","content_item",content_id)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{organization_id}/metrics/daily")
def upsert_daily_metrics(
    organization_id: UUID, payload: DailyMetricsInput,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id, "manage_settings")
    if payload.conversions > payload.visitors:
        raise HTTPException(status_code=422,detail="Conversions cannot exceed visitors")
    row=session.execute(text("""
        INSERT INTO daily_metrics (organization_id,metric_date,revenue,spend,visitors,conversions)
        VALUES (:org,:day,:revenue,:spend,:visitors,:conversions)
        ON CONFLICT (organization_id,metric_date) DO UPDATE SET
          revenue=EXCLUDED.revenue,spend=EXCLUDED.spend,visitors=EXCLUDED.visitors,
          conversions=EXCLUDED.conversions
        RETURNING id,metric_date,revenue,spend,visitors,conversions
    """),{"org":str(organization_id),"day":payload.metric_date,"revenue":payload.revenue,"spend":payload.spend,"visitors":payload.visitors,"conversions":payload.conversions}).mappings().one()
    metric_id=row["id"]
    _audit(session,organization_id,user,"metrics.daily.upserted","daily_metrics",metric_id,{"metric_date":payload.metric_date.isoformat()})
    session.commit()
    return dict(row)


@router.get("/{organization_id}/analytics/series")
def analytics_series(
    organization_id: UUID,
    days: int = Query(default=30,ge=7,le=365),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session,user,organization_id,"view_analytics")
    start=date.today()-timedelta(days=days-1)
    rows=session.execute(text("""
        SELECT metric_date,revenue,spend,visitors,conversions
        FROM daily_metrics
        WHERE organization_id=:org AND metric_date >= :start
        ORDER BY metric_date
    """),{"org":str(organization_id),"start":start}).mappings().all()
    by_day={row["metric_date"].isoformat():row for row in rows}
    series=[]
    for offset in range(days):
        day=(start+timedelta(days=offset)).isoformat()
        row=by_day.get(day)
        series.append({"date":day,"revenue":float(row["revenue"]) if row else 0,
                       "spend":float(row["spend"]) if row else 0,
                       "visitors":int(row["visitors"]) if row else 0,
                       "conversions":int(row["conversions"]) if row else 0})
    return {"range_days":days,"from_date":start.isoformat(),"to_date":date.today().isoformat(),"data":series}


class CampaignMetricInput(BaseModel):
    metric_date: date
    spend: Decimal = Field(default=Decimal(0), ge=0, max_digits=14, decimal_places=2)
    impressions: int = Field(default=0, ge=0, le=2_000_000_000)
    clicks: int = Field(default=0, ge=0, le=2_000_000_000)
    conversions: int = Field(default=0, ge=0, le=2_000_000_000)
    revenue: Decimal = Field(default=Decimal(0), ge=0, max_digits=14, decimal_places=2)


@router.put("/{organization_id}/campaigns/{campaign_id}/metrics")
def upsert_campaign_metric(
    organization_id: UUID, campaign_id: UUID, payload: CampaignMetricInput,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id, "manage_campaigns")
    if payload.clicks > payload.impressions:
        raise HTTPException(status_code=422, detail="Clicks cannot exceed impressions")
    if payload.conversions > payload.clicks:
        raise HTTPException(status_code=422, detail="Conversions cannot exceed clicks")
    campaign = session.execute(text("""
        SELECT id FROM marketing_campaigns
        WHERE id=:campaign AND organization_id=:org
    """), {"campaign":str(campaign_id),"org":str(organization_id)}).first()
    if campaign is None:
        raise HTTPException(status_code=404,detail="Campaign not found")
    row=session.execute(text("""
        INSERT INTO campaign_daily_metrics
          (organization_id,campaign_id,metric_date,spend,impressions,clicks,conversions,revenue)
        VALUES (:org,:campaign,:day,:spend,:impressions,:clicks,:conversions,:revenue)
        ON CONFLICT (campaign_id,metric_date) DO UPDATE SET
          spend=EXCLUDED.spend,impressions=EXCLUDED.impressions,clicks=EXCLUDED.clicks,
          conversions=EXCLUDED.conversions,revenue=EXCLUDED.revenue
        RETURNING id,campaign_id,metric_date,spend,impressions,clicks,conversions,revenue
    """), {"org":str(organization_id),"campaign":str(campaign_id),"day":payload.metric_date,"spend":payload.spend,"impressions":payload.impressions,"clicks":payload.clicks,"conversions":payload.conversions,"revenue":payload.revenue}).mappings().one()
    _audit(session,organization_id,user,"campaign.metrics.upserted","campaign",campaign_id,
           {"metric_date":payload.metric_date.isoformat()})
    session.commit()
    return dict(row)


@router.get("/{organization_id}/campaigns/performance")
def list_campaign_performance(
    organization_id: UUID,
    days: int = Query(default=30,ge=7,le=365),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _workspace(session, user, organization_id, "view_analytics")
    start=date.today()-timedelta(days=days-1)
    rows=session.execute(text("""
        SELECT c.id,c.name,c.channel,c.status,c.budget,
               COALESCE(SUM(m.spend),0) AS spend,
               COALESCE(SUM(m.impressions),0) AS impressions,
               COALESCE(SUM(m.clicks),0) AS clicks,
               COALESCE(SUM(m.conversions),0) AS conversions,
               COALESCE(SUM(m.revenue),0) AS revenue
        FROM marketing_campaigns c
        LEFT JOIN campaign_daily_metrics m
          ON m.campaign_id=c.id AND m.organization_id=c.organization_id AND m.metric_date>=:start
        WHERE c.organization_id=:org
        GROUP BY c.id,c.name,c.channel,c.status,c.budget
        ORDER BY c.created_at DESC
    """),{"org":str(organization_id),"start":start}).mappings().all()
    data=[]
    for row in rows:
        item=dict(row)
        item["spend"]=float(item["spend"])
        item["revenue"]=float(item["revenue"])
        item["budget"]=float(item["budget"])
        item["impressions"]=int(item["impressions"])
        item["clicks"]=int(item["clicks"])
        item["conversions"]=int(item["conversions"])
        item["click_through_rate"]=round(item["clicks"]/item["impressions"]*100,2) if item["impressions"] else 0
        item["conversion_rate"]=round(item["conversions"]/item["clicks"]*100,2) if item["clicks"] else 0
        item["return_on_ad_spend"]=round(item["revenue"]/item["spend"],2) if item["spend"] else None
        data.append(item)
    return {"range_days":days,"data":data}

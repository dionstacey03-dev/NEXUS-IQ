from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from nexus_iq.api.dependencies import get_tenant_session
from nexus_iq.core.database import set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user
from nexus_iq.services.copilot import answer_business_question
from nexus_iq.services.entitlements import require_permission

router = APIRouter(prefix="/organizations", tags=["AI copilot"])


class CopilotQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


def _load_workspace_context(
    session: Session, user: CurrentUser, organization_id: UUID, days: int
) -> dict:
    membership = session.execute(
        text("""
            SELECT o.name, o.currency, m.role
            FROM organizations o
            JOIN organization_members m ON m.organization_id = o.id
            WHERE o.id = :org AND m.auth_user_id = :user
        """),
        {"org": str(organization_id), "user": str(user.id)},
    ).mappings().first()
    if membership is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Workspace not found")
    require_permission(membership["role"], "view_analytics")

    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    demo_data = session.execute(text("SELECT EXISTS (SELECT 1 FROM audit_logs WHERE organization_id=:org AND action='demo.dataset.seeded')"), {"org": str(organization_id)}).scalar_one()
    start_date = date.today() - timedelta(days=days - 1)
    metrics = session.execute(
        text("""
            SELECT COALESCE(SUM(revenue), 0) AS revenue,
                   COALESCE(SUM(spend), 0) AS spend,
                   COALESCE(SUM(visitors), 0) AS visitors,
                   COALESCE(SUM(conversions), 0) AS conversions,
                   COUNT(*) AS recorded_days
            FROM daily_metrics
            WHERE organization_id = :org AND metric_date >= :start
        """),
        {"org": str(organization_id), "start": start_date},
    ).mappings().one()
    leads = session.execute(
        text("""
            SELECT COUNT(*) AS total,
                   COUNT(*) FILTER (WHERE status = 'qualified') AS qualified
            FROM leads
            WHERE organization_id = :org AND created_at >= :start
        """),
        {"org": str(organization_id), "start": start_date},
    ).mappings().one()
    campaign_rows = session.execute(
        text("""
            SELECT c.name, c.channel,
                   COALESCE(SUM(m.spend), 0) AS spend,
                   COALESCE(SUM(m.revenue), 0) AS revenue,
                   COALESCE(SUM(m.impressions), 0) AS impressions,
                   COALESCE(SUM(m.clicks), 0) AS clicks,
                   COALESCE(SUM(m.conversions), 0) AS conversions
            FROM marketing_campaigns c
            LEFT JOIN campaign_daily_metrics m
              ON m.campaign_id = c.id
             AND m.organization_id = c.organization_id
             AND m.metric_date >= :start
            WHERE c.organization_id = :org
            GROUP BY c.id, c.name, c.channel
            ORDER BY c.created_at DESC
        """),
        {"org": str(organization_id), "start": start_date},
    ).mappings().all()

    campaigns = []
    for row in campaign_rows:
        item = dict(row)
        item["spend"] = float(item["spend"])
        item["revenue"] = float(item["revenue"])
        item["impressions"] = int(item["impressions"])
        item["clicks"] = int(item["clicks"])
        item["conversions"] = int(item["conversions"])
        item["return_on_ad_spend"] = (
            round(item["revenue"] / item["spend"], 2) if item["spend"] else None
        )
        item["click_through_rate"] = (
            round(item["clicks"] / item["impressions"] * 100, 2)
            if item["impressions"] else 0
        )
        item["conversion_rate"] = (
            round(item["conversions"] / item["clicks"] * 100, 2)
            if item["clicks"] else 0
        )
        campaigns.append(item)

    return {
        "organization": membership["name"],
        "range_days": days,
        "demo_data": bool(demo_data),
        "currency": membership["currency"],
        "metrics": {
            "revenue": float(metrics["revenue"]),
            "spend": float(metrics["spend"]),
            "visitors": int(metrics["visitors"]),
            "conversions": int(metrics["conversions"]),
            "recorded_days": int(metrics["recorded_days"]),
            "leads": int(leads["total"]),
            "qualified_leads": int(leads["qualified"]),
        },
        "campaigns": campaigns,
    }


@router.post("/{organization_id}/copilot/ask")
def ask_copilot(
    organization_id: UUID,
    payload: CopilotQuestion,
    days: int = Query(default=30, ge=7, le=365),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    context = _load_workspace_context(session, user, organization_id, days)
    result = answer_business_question(payload.question.strip(), context)
    return {
        **result,
        "organization": context["organization"],
        "range_days": days,
        "disclaimer": (
            "Answers are grounded in recorded workspace data. Recommendations are suggestions only; "
            "no budgets, campaigns, leads, or content are changed automatically."
        ),
    }

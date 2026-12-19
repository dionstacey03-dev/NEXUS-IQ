from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from nexus_iq.api.dependencies import get_tenant_session
from nexus_iq.core.database import set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user
from nexus_iq.services.entitlements import require_permission

router = APIRouter(prefix="/organizations", tags=["analytics"])


@router.get("/{organization_id}/overview", summary="Get tenant-scoped business overview")
def get_overview(
    organization_id: UUID,
    days: int = Query(default=30, ge=7, le=365),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    membership = session.execute(
        text("""
            SELECT role FROM organization_members
            WHERE organization_id = :organization_id AND auth_user_id = :user_id
        """),
        {"organization_id": str(organization_id), "user_id": str(user.id)},
    ).first()
    if membership is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    require_permission(membership["role"], "view_analytics")

    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    currency = session.execute(
        text("SELECT currency FROM organizations WHERE id=:org"),
        {"org": str(organization_id)},
    ).scalar_one()
    start_date = date.today() - timedelta(days=days - 1)
    totals = session.execute(
        text("""
            SELECT COALESCE(SUM(revenue), 0) AS revenue,
                   COALESCE(SUM(spend), 0) AS spend,
                   COALESCE(SUM(visitors), 0) AS visitors,
                   COALESCE(SUM(conversions), 0) AS conversions,
                   COUNT(*) AS recorded_days
            FROM daily_metrics
            WHERE organization_id = :organization_id
              AND metric_date >= :start_date AND metric_date <= :end_date
        """),
        {"organization_id": str(organization_id), "start_date": start_date, "end_date": date.today()},
    ).mappings().one()
    lead_counts = session.execute(
        text("""
            SELECT COUNT(*) AS total,
                   COUNT(*) FILTER (WHERE status = 'qualified') AS qualified
            FROM leads WHERE organization_id = :organization_id
              AND created_at >= :start_date
        """),
        {"organization_id": str(organization_id), "start_date": start_date},
    ).mappings().one()
    demo_data = session.execute(text("""
        SELECT EXISTS (
            SELECT 1 FROM audit_logs
            WHERE organization_id=:org AND action='demo.dataset.seeded'
        )
    """), {"org": str(organization_id)}).scalar_one()
    revenue = float(totals["revenue"])
    spend = float(totals["spend"])
    visitors = int(totals["visitors"])
    conversions = int(totals["conversions"])
    return {
        "range_days": days,
        "from_date": start_date.isoformat(),
        "to_date": date.today().isoformat(),
        "has_data": int(totals["recorded_days"]) > 0 or int(lead_counts["total"]) > 0,
        "demo_data": bool(demo_data),
        "currency": currency,
        "revenue": revenue,
        "spend": spend,
        "visitors": visitors,
        "conversions": conversions,
        "conversion_rate": round(conversions / visitors * 100, 2) if visitors else 0,
        "leads": int(lead_counts["total"]),
        "qualified_leads": int(lead_counts["qualified"]),
        "recorded_days": int(totals["recorded_days"]),
    }

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from nexus_iq.api.dependencies import get_tenant_session
from nexus_iq.core.database import set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user
from nexus_iq.services.demo_data import build_demo_dataset

router = APIRouter(prefix="/organizations", tags=["demo workspace"])


@router.post("/{organization_id}/demo-data/seed", status_code=status.HTTP_201_CREATED)
def seed_demo_workspace(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    membership = session.execute(text("""
        SELECT o.name, o.slug, m.role
        FROM organizations o
        JOIN organization_members m ON m.organization_id=o.id
        WHERE o.id=:org AND m.auth_user_id=:user
    """), {"org": str(organization_id), "user": str(user.id)}).mappings().first()
    if membership is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if membership["role"] != "owner":
        raise HTTPException(status_code=403, detail="Only workspace owners can seed demo data")
    if "demo" not in (membership["name"] + " " + membership["slug"]).lower():
        raise HTTPException(status_code=403, detail="Demo data can only be added to a clearly named demo workspace")

    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    seeded = session.execute(text("""
        SELECT id FROM audit_logs
        WHERE organization_id=:org AND action='demo.dataset.seeded'
        LIMIT 1
    """), {"org": str(organization_id)}).first()
    if seeded:
        return {"status": "already_seeded", "demo_data": True,
                "message": "This demo workspace already contains its sample dataset."}

    existing = session.execute(text("""
        SELECT
          (SELECT COUNT(*) FROM daily_metrics WHERE organization_id=:org) AS metrics,
          (SELECT COUNT(*) FROM leads WHERE organization_id=:org) AS leads,
          (SELECT COUNT(*) FROM marketing_campaigns WHERE organization_id=:org) AS campaigns
    """), {"org": str(organization_id)}).mappings().one()
    if any(existing[key] for key in ("metrics", "leads", "campaigns")):
        raise HTTPException(
            status_code=409,
            detail="This workspace already contains business records. Demo seeding will not mix sample data with existing records.",
        )

    dataset = build_demo_dataset(date.today())
    for row in dataset["daily_metrics"]:
        session.execute(text("""
            INSERT INTO daily_metrics (organization_id, metric_date, revenue, spend, visitors, conversions)
            VALUES (:org, :metric_date, :revenue, :spend, :visitors, :conversions)
        """), {"org": str(organization_id), **row})

    for row in dataset["leads"]:
        session.execute(text("""
            INSERT INTO leads (organization_id, full_name, email, company, source, status, score, created_at)
            VALUES (:org, :full_name, :email, :company, :source, :status, :score, :created_at)
        """), {"org": str(organization_id), **row})

    campaign_ids = {}
    for row in dataset["campaigns"]:
        campaign = session.execute(text("""
            INSERT INTO marketing_campaigns
              (organization_id, name, channel, status, budget, starts_at, ends_at)
            VALUES (:org, :name, :channel, :status, :budget, :starts_at, :ends_at)
            RETURNING id
        """), {"org": str(organization_id), **{k: v for k, v in row.items() if k != "campaign_index"}}).scalar_one()
        campaign_ids[row["campaign_index"]] = campaign

    for row in dataset["campaign_metrics"]:
        session.execute(text("""
            INSERT INTO campaign_daily_metrics
              (organization_id, campaign_id, metric_date, spend, impressions, clicks, conversions, revenue)
            VALUES (:org, :campaign, :metric_date, :spend, :impressions, :clicks, :conversions, :revenue)
        """), {
            "org": str(organization_id),
            "campaign": campaign_ids[row["campaign_index"]],
            **{k: v for k, v in row.items() if k != "campaign_index"},
        })

    session.execute(text("""
        INSERT INTO audit_logs (organization_id, actor_user_id, action, resource_type, resource_id, metadata)
        VALUES (:org, :actor, 'demo.dataset.seeded', 'demo_dataset', :resource_id,
                CAST(:metadata AS jsonb))
    """), {
        "org": str(organization_id), "actor": str(user.id),
        "resource_id": str(organization_id),
        "metadata": '{"version":1,"currency":"LKR","synthetic":true}',
    })
    session.commit()
    return {
        "status": "seeded",
        "demo_data": True,
        "currency": "LKR",
        "counts": {
            "daily_metrics": len(dataset["daily_metrics"]),
            "leads": len(dataset["leads"]),
            "campaigns": len(dataset["campaigns"]),
            "campaign_metrics": len(dataset["campaign_metrics"]),
        },
        "message": "Synthetic Sri Lankan business data has been added to this demo workspace only.",
    }

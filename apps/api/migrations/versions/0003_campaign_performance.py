"""Add tenant-scoped daily campaign performance.

Revision ID: 0003_campaign_performance
Revises: 0002_content_calendar
"""
from alembic import op

revision = "0003_campaign_performance"
down_revision = "0002_content_calendar"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    statements = [
        """CREATE TABLE campaign_daily_metrics (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            campaign_id uuid NOT NULL REFERENCES marketing_campaigns(id) ON DELETE CASCADE,
            metric_date date NOT NULL,
            spend numeric(14,2) NOT NULL DEFAULT 0 CHECK (spend >= 0),
            impressions integer NOT NULL DEFAULT 0 CHECK (impressions >= 0),
            clicks integer NOT NULL DEFAULT 0 CHECK (clicks >= 0),
            conversions integer NOT NULL DEFAULT 0 CHECK (conversions >= 0),
            revenue numeric(14,2) NOT NULL DEFAULT 0 CHECK (revenue >= 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (campaign_id, metric_date)
        )""",
        "CREATE INDEX ix_campaign_metrics_org_date ON campaign_daily_metrics(organization_id, metric_date DESC)",
        "ALTER TABLE campaign_daily_metrics ENABLE ROW LEVEL SECURITY",
        """CREATE POLICY tenant_campaign_daily_metrics ON campaign_daily_metrics
           USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)
           WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    ]
    for statement in statements:
        connection.exec_driver_sql(statement)


def downgrade() -> None:
    op.get_bind().exec_driver_sql("DROP TABLE IF EXISTS campaign_daily_metrics")

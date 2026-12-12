"""Add tenant-scoped content calendar.

Revision ID: 0002_content_calendar
Revises: 0001_initial
"""
from alembic import op

revision = "0002_content_calendar"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    statements = [
        """CREATE TABLE content_items (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            title varchar(180) NOT NULL,
            body text,
            channel varchar(40) NOT NULL,
            status varchar(24) NOT NULL DEFAULT 'idea'
              CHECK (status IN ('idea','draft','review','scheduled','published','cancelled')),
            scheduled_for timestamptz,
            published_at timestamptz,
            created_by_user_id uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )""",
        "CREATE INDEX ix_content_org_schedule ON content_items(organization_id, scheduled_for)",
        "CREATE INDEX ix_content_org_status ON content_items(organization_id, status)",
        "ALTER TABLE content_items ENABLE ROW LEVEL SECURITY",
        """CREATE POLICY tenant_content_items ON content_items
           USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)
           WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    ]
    for statement in statements:
        connection.exec_driver_sql(statement)


def downgrade() -> None:
    connection = op.get_bind()
    connection.exec_driver_sql("DROP TABLE IF EXISTS content_items")

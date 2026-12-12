"""Persist explicitly simulated, tenant-scoped demo subscriptions.

Revision ID: 0006_demo_subscriptions
Revises: 0005_automation_engine
"""
from alembic import op

revision = "0006_demo_subscriptions"
down_revision = "0005_automation_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    statements = [
        """CREATE TABLE demo_subscriptions (
            organization_id uuid PRIMARY KEY REFERENCES organizations(id) ON DELETE CASCADE,
            plan_id varchar(20) NOT NULL DEFAULT 'starter'
              CHECK (plan_id IN ('starter','growth','scale')),
            status varchar(20) NOT NULL DEFAULT 'active'
              CHECK (status IN ('active','cancelled')),
            demo_mode boolean NOT NULL DEFAULT true CHECK (demo_mode = true),
            updated_by_user_id uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )""",
        "ALTER TABLE demo_subscriptions ENABLE ROW LEVEL SECURITY",
        """CREATE POLICY tenant_demo_subscriptions ON demo_subscriptions
           USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)
           WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    ]
    for statement in statements:
        connection.exec_driver_sql(statement)


def downgrade() -> None:
    op.get_bind().exec_driver_sql("DROP TABLE IF EXISTS demo_subscriptions")

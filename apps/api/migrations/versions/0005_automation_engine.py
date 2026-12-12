"""Add tenant-scoped workflow automation and execution history.

Revision ID: 0005_automation_engine
Revises: 0004_workspace_currency
"""
from alembic import op

revision = "0005_automation_engine"
down_revision = "0004_workspace_currency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    statements = [
        """CREATE TABLE automation_workflows (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            name varchar(160) NOT NULL,
            description varchar(500),
            trigger_type varchar(40) NOT NULL DEFAULT 'manual'
              CHECK (trigger_type IN ('manual','lead_created','lead_status_changed')),
            trigger_config jsonb NOT NULL DEFAULT '{}'::jsonb,
            action_type varchar(40) NOT NULL
              CHECK (action_type IN ('create_audit_note','update_lead_status')),
            action_config jsonb NOT NULL DEFAULT '{}'::jsonb,
            is_active boolean NOT NULL DEFAULT false,
            created_by_user_id uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )""",
        "CREATE INDEX ix_automation_org_active ON automation_workflows(organization_id, is_active)",
        """CREATE TABLE automation_runs (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            workflow_id uuid NOT NULL REFERENCES automation_workflows(id) ON DELETE CASCADE,
            status varchar(20) NOT NULL CHECK (status IN ('success','failed','skipped')),
            trigger_source varchar(40) NOT NULL,
            result jsonb NOT NULL DEFAULT '{}'::jsonb,
            error_message varchar(500),
            started_at timestamptz NOT NULL DEFAULT now(),
            finished_at timestamptz
        )""",
        "CREATE INDEX ix_automation_runs_org_started ON automation_runs(organization_id, started_at DESC)",
        "ALTER TABLE automation_workflows ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE automation_runs ENABLE ROW LEVEL SECURITY",
        """CREATE POLICY tenant_automation_workflows ON automation_workflows
           USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)
           WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
        """CREATE POLICY tenant_automation_runs ON automation_runs
           USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)
           WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    ]
    for statement in statements:
        connection.exec_driver_sql(statement)


def downgrade() -> None:
    connection = op.get_bind()
    connection.exec_driver_sql("DROP TABLE IF EXISTS automation_runs")
    connection.exec_driver_sql("DROP TABLE IF EXISTS automation_workflows")

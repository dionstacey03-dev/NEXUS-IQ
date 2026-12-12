"""Initial NEXUS IQ tenant-aware schema.

Revision ID: 0001_initial
Revises:
"""
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

STATEMENTS = [
    "CREATE EXTENSION IF NOT EXISTS pgcrypto",
    """CREATE TABLE organizations (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name varchar(160) NOT NULL, slug varchar(80) NOT NULL UNIQUE, created_by_user_id uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now())""",
    """CREATE TABLE organization_members (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, auth_user_id uuid NOT NULL, role varchar(24) NOT NULL DEFAULT 'member' CHECK (role IN ('owner','admin','analyst','member')), created_at timestamptz NOT NULL DEFAULT now(), UNIQUE (organization_id, auth_user_id))""",
    "CREATE INDEX ix_org_members_auth_user ON organization_members(auth_user_id)",
    """CREATE TABLE leads (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, full_name varchar(160) NOT NULL, email varchar(320), company varchar(160), source varchar(80), status varchar(24) NOT NULL DEFAULT 'new' CHECK (status IN ('new','qualified','contacted','converted','lost')), score integer NOT NULL DEFAULT 0 CHECK (score BETWEEN 0 AND 100), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now())""",
    "CREATE INDEX ix_leads_org_created ON leads(organization_id, created_at DESC)",
    "CREATE INDEX ix_leads_org_status ON leads(organization_id, status)",
    """CREATE TABLE marketing_campaigns (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, name varchar(160) NOT NULL, channel varchar(40) NOT NULL, status varchar(24) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','scheduled','active','paused','completed')), budget numeric(14,2) NOT NULL DEFAULT 0 CHECK (budget >= 0), starts_at timestamptz, ends_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now())""",
    "CREATE INDEX ix_campaigns_org_status ON marketing_campaigns(organization_id, status)",
    """CREATE TABLE daily_metrics (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, metric_date date NOT NULL, revenue numeric(14,2) NOT NULL DEFAULT 0, spend numeric(14,2) NOT NULL DEFAULT 0, visitors integer NOT NULL DEFAULT 0, conversions integer NOT NULL DEFAULT 0, created_at timestamptz NOT NULL DEFAULT now(), UNIQUE (organization_id, metric_date), CHECK (revenue >= 0 AND spend >= 0 AND visitors >= 0 AND conversions >= 0))""",
    """CREATE TABLE audit_logs (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE, actor_user_id uuid, action varchar(100) NOT NULL, resource_type varchar(80) NOT NULL, resource_id uuid, metadata jsonb NOT NULL DEFAULT '{}'::jsonb, created_at timestamptz NOT NULL DEFAULT now())""",
    "CREATE INDEX ix_audit_org_created ON audit_logs(organization_id, created_at DESC)",
    "ALTER TABLE organizations ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE organization_members ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE leads ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE marketing_campaigns ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE daily_metrics ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY",
    """CREATE POLICY organizations_read ON organizations FOR SELECT USING (id = NULLIF(current_setting('app.current_org_id', true), '')::uuid OR created_by_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid OR EXISTS (SELECT 1 FROM organization_members m WHERE m.organization_id = id AND m.auth_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid))""",
    """CREATE POLICY organizations_create ON organizations FOR INSERT WITH CHECK (created_by_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)""",
    """CREATE POLICY organizations_update ON organizations FOR UPDATE USING (id = NULLIF(current_setting('app.current_org_id', true), '')::uuid) WITH CHECK (id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    """CREATE POLICY members_read ON organization_members FOR SELECT USING (auth_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid OR organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    """CREATE POLICY members_create ON organization_members FOR INSERT WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid OR (auth_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid AND EXISTS (SELECT 1 FROM organizations o WHERE o.id = organization_id AND o.created_by_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)))""",
    """CREATE POLICY members_update ON organization_members FOR UPDATE USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid) WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    """CREATE POLICY tenant_leads ON leads USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid) WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    """CREATE POLICY tenant_campaigns ON marketing_campaigns USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid) WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    """CREATE POLICY tenant_daily_metrics ON daily_metrics USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid) WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
    """CREATE POLICY tenant_audit_logs ON audit_logs USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid) WITH CHECK (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)""",
]


def upgrade() -> None:
    connection = op.get_bind()
    for statement in STATEMENTS:
        connection.exec_driver_sql(statement)


def downgrade() -> None:
    raise RuntimeError("Initial production schema downgrade is intentionally blocked; restore from a Neon branch or backup.")

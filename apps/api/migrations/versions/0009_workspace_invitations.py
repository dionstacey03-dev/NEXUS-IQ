"""Add secure, tenant-scoped workspace invitations.

Revision ID: 0009_workspace_invites
Revises: 0008_orgs_read_rls
"""
from alembic import op

revision = "0009_workspace_invites"
down_revision = "0008_orgs_read_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    statements = [
        """CREATE TABLE workspace_invitations (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            invited_email varchar(254) NOT NULL,
            role varchar(20) NOT NULL CHECK (role IN ('admin','analyst','member')),
            token_hash char(64) NOT NULL UNIQUE,
            status varchar(20) NOT NULL DEFAULT 'pending'
              CHECK (status IN ('pending','accepted','revoked')),
            invited_by_user_id uuid NOT NULL,
            accepted_by_user_id uuid,
            created_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL,
            accepted_at timestamptz,
            revoked_at timestamptz,
            CHECK ((status = 'accepted') = (accepted_at IS NOT NULL)),
            CHECK ((status = 'accepted') = (accepted_by_user_id IS NOT NULL)),
            CHECK ((status = 'revoked') = (revoked_at IS NOT NULL))
        )""",
        """CREATE UNIQUE INDEX uq_workspace_invites_pending_email
           ON workspace_invitations (organization_id, lower(invited_email))
           WHERE status = 'pending'""",
        """CREATE INDEX ix_workspace_invites_org_status
           ON workspace_invitations (organization_id, status, created_at DESC)""",
        "ALTER TABLE workspace_invitations ENABLE ROW LEVEL SECURITY",
        """CREATE POLICY workspace_invites_select ON workspace_invitations
           FOR SELECT USING (
             organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
             OR (
               lower(invited_email) = lower(NULLIF(current_setting('app.current_user_email', true), ''))
               AND status = 'pending'
             )
           )""",
        """CREATE POLICY workspace_invites_insert ON workspace_invitations
           FOR INSERT WITH CHECK (
             organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
             AND invited_by_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
           )""",
        """CREATE POLICY workspace_invites_update ON workspace_invitations
           FOR UPDATE
           USING (
             organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
             OR (
               lower(invited_email) = lower(NULLIF(current_setting('app.current_user_email', true), ''))
               AND status = 'pending'
             )
           )
           WITH CHECK (
             organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
             OR (
               lower(invited_email) = lower(NULLIF(current_setting('app.current_user_email', true), ''))
               AND status = 'accepted'
               AND accepted_by_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
             )
           )""",
        """CREATE POLICY workspace_invites_delete ON workspace_invitations
           FOR DELETE USING (
             organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
           )""",
    ]
    for statement in statements:
        connection.exec_driver_sql(statement)


def downgrade() -> None:
    op.get_bind().exec_driver_sql("DROP TABLE IF EXISTS workspace_invitations")

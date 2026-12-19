"""Correct workspace membership lookup in organization RLS.

Revision ID: 0008_fix_organizations_read_policy
Revises: 0007_member_delete_policy
"""
from alembic import op

revision = "0008_fix_organizations_read_policy"
down_revision = "0007_member_delete_policy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    connection.exec_driver_sql("DROP POLICY IF EXISTS organizations_read ON organizations")
    connection.exec_driver_sql(
        """CREATE POLICY organizations_read ON organizations
           FOR SELECT
           USING (
               id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
               OR created_by_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
               OR EXISTS (
                   SELECT 1
                   FROM organization_members AS m
                   WHERE m.organization_id = organizations.id
                     AND m.auth_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
               )
           )"""
    )


def downgrade() -> None:
    connection = op.get_bind()
    connection.exec_driver_sql("DROP POLICY IF EXISTS organizations_read ON organizations")
    connection.exec_driver_sql(
        """CREATE POLICY organizations_read ON organizations
           FOR SELECT
           USING (
               id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
               OR created_by_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
           )"""
    )

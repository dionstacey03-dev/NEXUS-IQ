"""Allow authorized workspace administrators to remove members.

Revision ID: 0007_member_delete_policy
Revises: 0006_demo_subscriptions
"""
from alembic import op

revision = "0007_member_delete_policy"
down_revision = "0006_demo_subscriptions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql(
        """CREATE POLICY members_delete ON organization_members
           FOR DELETE
           USING (organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)"""
    )


def downgrade() -> None:
    op.get_bind().exec_driver_sql("DROP POLICY IF EXISTS members_delete ON organization_members")

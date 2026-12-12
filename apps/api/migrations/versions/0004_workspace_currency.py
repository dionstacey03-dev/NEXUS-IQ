"""Add configurable ISO currency to each workspace.

Revision ID: 0004_workspace_currency
Revises: 0003_campaign_performance
"""
from alembic import op

revision = "0004_workspace_currency"
down_revision = "0003_campaign_performance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql(
        "ALTER TABLE organizations ADD COLUMN currency varchar(3) NOT NULL DEFAULT 'LKR' "
        "CHECK (currency ~ '^[A-Z]{3}$')"
    )


def downgrade() -> None:
    op.get_bind().exec_driver_sql("ALTER TABLE organizations DROP COLUMN currency")

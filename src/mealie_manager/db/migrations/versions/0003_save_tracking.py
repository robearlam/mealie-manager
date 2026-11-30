"""Track what a save wrote: entry ids, the shopping list id and entries to delete

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("plan_slots", sa.Column("mealie_entry_id", sa.String(), nullable=True))
    op.add_column("plans", sa.Column("mealie_list_id", sa.String(), nullable=True))
    op.add_column(
        "plans",
        sa.Column("stale_entry_ids", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
    )


def downgrade() -> None:
    with op.batch_alter_table("plans") as batch:
        batch.drop_column("stale_entry_ids")
        batch.drop_column("mealie_list_id")
    with op.batch_alter_table("plan_slots") as batch:
        batch.drop_column("mealie_entry_id")

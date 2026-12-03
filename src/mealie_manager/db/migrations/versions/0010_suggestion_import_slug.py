"""Imported slug and read-back error on suggestions

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-03
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("suggestions") as batch:
        batch.add_column(sa.Column("imported_slug", sa.String(), nullable=True))
        batch.add_column(sa.Column("readback_error", sa.String(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("suggestions") as batch:
        batch.drop_column("readback_error")
        batch.drop_column("imported_slug")
